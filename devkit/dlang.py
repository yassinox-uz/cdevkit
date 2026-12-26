"""What is particular to D: its three compilers, their flags, its modules and its comments.

The rest of the DevKit describes a build with toolchain.BuildOptions. For C and C++ that becomes
a GCC command; for D this module writes it for the compiler that is installed:

  gdc    GCC's D compiler: GCC's own flags, so every run mode works (but not AddressSanitizer)
  ldc2   the LLVM one (Homebrew's `ldc`)
  dmd    the reference compiler (the one winget installs on Windows)

Pure logic, no Qt.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import system

GDC, LDC, DMD = "gdc", "ldc", "dmd"
FAMILY_NAME = {GDC: "GDC", LDC: "LDC", DMD: "DMD"}
# Where the DMD installer puts itself when nobody changes the folder. Its PATH entry only
# reaches programs started afterwards, so it is looked for here too.
_DMD_WINDOWS = (Path(r"C:\D\dmd2\windows\bin64"), Path(r"C:\D\dmd2\windows\bin"))


# ---------------------------------------------------------------- compilers
def find_compiler() -> str | None:
    """GDC first (it is GCC, like the C and C++ compilers here), then LDC, then DMD."""
    for name in ("gdc", "ldc2", "dmd"):
        found = system.find_tool(name)
        if found:
            return found
    if system.IS_WINDOWS:
        return next((str(d / "dmd.exe") for d in _DMD_WINDOWS if (d / "dmd.exe").is_file()), None)
    return None


def default_name() -> str:
    """The compiler the setup app installs on this system."""
    return "dmd" if system.IS_WINDOWS else "ldc2" if system.IS_MAC else "gdc"


def family(compiler: str) -> str:
    """gdc, ldc or dmd, from the compiler's file name (gdc-15, ldc2.exe, x86_64-linux-gnu-gdc)."""
    name = re.split(r"[\\/]", str(compiler))[-1].lower()
    if "gdc" in name:
        return GDC
    return LDC if name.startswith("ldc") else DMD


def parse_version(banner: str) -> str | None:
    """'DMD64 D Compiler v2.114.0' or 'LDC - the LLVM D compiler (1.41.0):' -> the number."""
    m = re.search(r"(?:\bv|\()(\d+\.\d+(?:\.\d+)?)", banner)
    return m.group(1) if m else None


# ------------------------------------------------------------------- command
# DMD's names for the flags people type most, and what the other two call them. Extra flags are
# written DMD's way (as every D tutorial does) and work with whichever compiler is installed.
_OWN_NAMES = {
    GDC: {"-version": "-fversion", "-debug": "-fdebug", "-unittest": "-funittest", "-release": "-frelease",
          "-betterC": "-fno-druntime"},
    LDC: {"-version": "-d-version", "-debug": "-d-debug"},
}


def own_flags(fam: str, flags: list[str]) -> list[str]:
    """['-version=LOCAL'] -> ['-fversion=LOCAL'] for GDC, ['-d-version=LOCAL'] for LDC."""
    names = _OWN_NAMES.get(fam, {})
    out = []
    for flag in flags:
        name, eq, value = flag.partition("=")
        out.append(names.get(name, name) + eq + value)
    return out


def _dmd_level(level: str) -> list[str]:
    """DMD optimises or it does not: there is nothing between."""
    return ["-O", "-inline"] if level in ("-O2", "-O3") else []


def build_command(compiler: str, sources: list[Path], output: Path, opts, extra: list[str]) -> list[str]:
    """The command that builds `sources` into `output`. `opts` is a toolchain.BuildOptions.

    Asserts, contracts and bounds checks stay on at every level: -release removes them, and a
    program must not behave differently because it was optimised. Add it in Extra flags."""
    fam = family(compiler)
    extra = own_flags(fam, extra)
    if fam == GDC:
        return _gdc_command(compiler, sources, output, opts, extra)
    cmd = [compiler]
    if fam == DMD:
        if system.IS_WINDOWS:
            cmd.append("-m64")
        cmd += _dmd_level(opts.optimisation)
        if opts.werror and "-inline" in cmd:
            cmd.remove("-inline")          # it warns about D's own library (see is_library_noise)
    else:
        cmd.append("-O1" if opts.optimisation == "-Og" else opts.optimisation)
    if opts.debug:
        cmd.append("-g")
    if opts.werror:
        cmd.append("-w")                   # warnings are shown and stop the build
    elif opts.warnings:
        cmd.append("-wi")                  # warnings are shown
    if fam == LDC and opts.sanitize:
        cmd += ["-fsanitize=address", "-frame-pointer=all"]
    if opts.static or opts.static_runtime:
        cmd += _static_flags(fam)
    if opts.strip and system.IS_LINUX:
        cmd.append("-L=-s")
    if fam == DMD and system.IS_WINDOWS:
        # Without Visual Studio, DMD links with the libraries it ships and forgets this one:
        # "undefined symbol: fprintf". It exists in Visual Studio too, so it is always safe.
        cmd.append("-L=legacy_stdio_definitions.lib")
    cmd.append("-vcolumns")
    cmd += [f"-I={d}" for d in opts.include_dirs]
    cmd += extra
    cmd += [str(s) for s in sources]
    return cmd + [f"-od={output.parent.parent / 'build'}", f"-of={output}"]


def _static_flags(fam: str) -> list[str]:
    """Put D's own library in the executable. Windows and macOS builds already have it inside."""
    if not system.IS_LINUX:
        return []
    return ["-defaultlib=:libphobos2.a"] if fam == DMD else ["-link-defaultlib-shared=false"]


def _gdc_command(compiler: str, sources: list[Path], output: Path, opts, extra: list[str]) -> list[str]:
    cmd = [compiler, opts.optimisation]
    if opts.debug:
        cmd.append("-g")
    if opts.warnings:
        cmd += ["-Wall", "-Wextra"]
    if opts.werror:
        cmd.append("-Werror")
    if opts.static or opts.static_runtime:
        cmd += ["-static-libphobos", "-static-libgcc"]
    if opts.strip and not system.IS_MAC:
        cmd.append("-s")
    cmd.append("-fdiagnostics-color=never")
    cmd += [f"-I{d}" for d in opts.include_dirs]
    cmd += extra
    return cmd + [str(s) for s in sources] + ["-o", str(output)]


def assembly_flags(compiler: str) -> list[str]:
    """What turns a build into an assembly listing. DMD has no .s output: it prints a listing."""
    return {LDC: ["-output-s", "-x86-asm-syntax=intel"], DMD: ["-c", "-vasm"]}[family(compiler)]


# ---------------------------------------------------------- comments and strings
def strip_noise(text: str, keep_strings: bool = False) -> str:
    """`text` with comments and string contents blanked out (line breaks and positions kept).
    D has /+ comments that nest +/, `raw strings` and r"raw strings" besides C's."""
    out: list[str] = []
    i, n = 0, len(text)

    def blank(part: str) -> str:
        return "".join(c if c == "\n" else " " for c in part)
    while i < n:
        two = text[i:i + 2]
        c = text[i]
        if two == "//":
            j = text.find("\n", i)
            j = n if j < 0 else j
        elif two == "/*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
        elif two == "/+":
            depth, j = 1, i + 2
            while j < n and depth:
                step = text[j:j + 2]
                depth += (step == "/+") - (step == "+/")
                j += 2 if step in ("/+", "+/") else 1
        elif c in "\"'`":
            raw = c == "`" or (c == '"' and i > 0 and text[i - 1] == "r"
                               and not (i > 1 and (text[i - 2].isalnum() or text[i - 2] == "_")))
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" and not raw else 1
            j = min(j + 1, n)
            part = text[i:j]
            out.append(part if keep_strings or len(part) < 2 else c + blank(part[1:-1]) + c)
            i = j
            continue
        else:
            out.append(c)
            i += 1
            continue
        out.append(blank(text[i:j]))
        i = j
    return "".join(out)


# main() in D: void or int, with attributes after it, and possibly a one-line body (=>).
_MAIN = re.compile(r"(?<![\w.])(?:void|int|auto|noreturn)\s+main\s*\([^;{}()]*\)[^;{}()=]{0,120}(?:\{|=>)")


def has_main(text: str) -> bool:
    return _MAIN.search(strip_noise(text)) is not None


# ------------------------------------------------------------------- modules
_MODULE = re.compile(r"\bmodule\s+([\w.]+)\s*;")
_IMPORT = re.compile(r"\bimport\s+([^;(){}]+);")
_IDENTIFIER = re.compile(r"[A-Za-z_]\w*")
# Where a project keeps its modules, seen from its root (DUB's layouts).
_SOURCE_DIRS = ("", "source", "src")


def module_name(path: Path, text: str | None = None) -> str:
    """The name in the file's `module` line, or its file name when it has none."""
    if text is None:
        text = _read(path)
    m = _MODULE.search(strip_noise(text))
    return m.group(1) if m else path.stem


def module_line(stem: str) -> str:
    """The `module` line a file called `stem`.d needs, or "" when its name will do. A module's
    name must be an identifier, so 01_hello.d and two-sum.d do not compile without one."""
    if _IDENTIFIER.fullmatch(stem):
        return ""
    name = re.sub(r"\W", "_", stem)
    return f"module {'m' if name[:1].isdigit() else ''}{name};\n\n"


def imported_modules(text: str) -> list[str]:
    """['std.stdio', 'geometry.point'] from every import, wherever it is written."""
    found: list[str] = []
    for m in _IMPORT.finditer(strip_noise(text)):
        # "a = b.c" renames, ": x, y" picks names (always last): only the module's name matters.
        for part in m.group(1).split(":")[0].split(","):
            name = part.split("=")[-1].strip()
            if re.fullmatch(r"\w+(?:\s*\.\s*\w+)*", name):
                found.append(re.sub(r"\s", "", name))
    return list(dict.fromkeys(found))


def _read(path: Path) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(400_000)
    except OSError:
        return ""


def local_modules(sources: list[Path], roots: list[Path]) -> tuple[list[Path], list[Path]]:
    """(files, folders): the project's own modules that `sources` import, directly or not, and
    the folders to give the compiler as -I. D has no header to include: an imported module must be
    compiled too, so a one-file build needs these files on its command line.
    `roots` are the folders searched, the closest first. std, core and etc are the library's."""
    files: list[Path] = []
    folders: list[Path] = []
    queue = [Path(s).resolve() for s in sources]
    seen = set(queue)
    while queue and len(seen) < 300:
        here = queue.pop(0)
        for name in imported_modules(_read(here)):
            parts = name.split(".")
            if parts[0] in ("std", "core", "etc", "object"):
                continue
            hit = next(((base / sub, cand) for base in dict.fromkeys([here.parent, *roots]) for sub in _SOURCE_DIRS
                        for cand in (base.joinpath(sub, *parts[:-1], parts[-1] + ".d"),
                                     base.joinpath(sub, *parts, "package.d")) if cand.is_file()), None)
            if not hit:
                continue
            folder, file = hit[0].resolve(), hit[1].resolve()
            if folder not in folders:
                folders.append(folder)
            if file not in seen:
                seen.add(file)
                files.append(file)
                queue.append(file)
    return files, folders


# --------------------------------------------------------------- diagnostics
_DMD_DIAG = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:()\n]+?\.di?)\((?P<line>\d+)(?:,(?P<col>\d+))?\):\s"
                       r"(?P<rest>.*)$")
_SEVERITY = {"Error": "error", "Warning": "warning", "Deprecation": "warning"}


def gcc_style(line: str) -> str:
    """'a.d(2,22): Error: x' as 'a.d:2:22: error: x'. DMD and LDC write the first form; every
    colour, underline, double-click and hint of the DevKit reads the second, GCC's."""
    m = _DMD_DIAG.match(line)
    if not m:
        return line
    where = f"{m['file']}:{m['line']}:" + (f"{m['col']}:" if m["col"] else "")
    word, sep, message = m["rest"].partition(": ")
    if sep and word in _SEVERITY:
        return f"{where} {_SEVERITY[word]}: {message}"
    return f"{where} note: {m['rest'].strip()}"


def is_library_noise(line: str) -> bool:
    """DMD's -inline complains about functions it cannot inline, mostly in D's own library: a
    program that only calls gcd() gets one. Nothing in the user's code can be done about it."""
    return ": warning: cannot inline function" in line


# ------------------------------------------------------------ DMD's listing
_LISTED = re.compile(r"^[0-9a-f]{4,}:\s+(?:[0-9A-F]{2} )+\s*(?P<code>\S.*)$")
_LIST_LABEL = re.compile(r"^([\w$@.]+):$")


def is_listing_line(line: str) -> bool:
    return bool(_LISTED.match(line) or _LIST_LABEL.match(line))


def clean_listing(text: str, module: str) -> list[str]:
    """`dmd -vasm` made readable: only the functions of `module` (not the library templates it
    uses), without addresses and machine code. DMD does not say which source line is which."""
    prefix = "_D" + "".join(f"{len(p)}{p}" for p in module.split("."))
    out: list[str] = []
    ours = False
    for line in text.splitlines():
        label = _LIST_LABEL.match(line)
        if label:
            ours = label.group(1) == "_Dmain" or label.group(1).startswith(prefix)
            if ours:
                out += [""] * bool(out) + [line]
            continue
        code = _LISTED.match(line)
        if ours and code:
            out.append("        " + " ".join(code.group("code").split()))
    return out


def demangle(text: str) -> str:
    """_D1a3sumFAiZi -> a.sum(int[]), with binutils' c++filt when it is there. LLVM's (macOS) has
    no "-s dlang" and reads D names by itself; its answer to that option is the word "dlang"."""
    filt = system.find_tool("c++filt")
    if not filt:
        return text
    for options in (["-s", "dlang"], []):
        rc, out = system.run_capture([filt, *options], env=system.toolchain_env(), timeout=30, input_text=text)
        if rc == 0 and len(out.splitlines()) == len(text.splitlines()):    # one line out for each line in
            return out
    return text
