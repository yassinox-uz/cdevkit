"""Builds the compiler command line used by the launcher: GCC for C and C++, and for D whichever
of GDC, LDC or DMD is installed (see dlang.py). Pure logic, easy to test."""

from __future__ import annotations

import json
import os
import re
import shlex
import statistics
import subprocess
import threading
from dataclasses import dataclass, replace
from pathlib import Path

from . import dlang, languages, system
from .languages import LANGUAGES

STANDARDS = {key: list(lang.standards) for key, lang in LANGUAGES.items()}
DEFAULT_STANDARD = {key: lang.default_standard for key, lang in LANGUAGES.items()}
OPTIMISATIONS = ["-O0", "-Og", "-O2", "-O3"]


detect_language = languages.detect


@dataclass
class BuildOptions:
    language: str = "cpp"          # a key of languages.LANGUAGES: "c", "cpp" or "d"
    standard: str = "c++20"
    optimisation: str = "-O0"
    warnings: bool = True
    debug: bool = True
    werror: bool = False
    ub_trap: bool = False
    static: bool = False
    gnu: bool = False              # gnu17 instead of c17 (GCC extensions)
    extra_flags: str = ""
    gcc_major: int = 0             # 0 = assume a recent GCC
    strip: bool = False            # -s: drop symbols, a smaller executable
    static_runtime: bool = False   # -static-libgcc (-static-libstdc++): where -static is not allowed
    sanitize: bool = False         # AddressSanitizer + UndefinedBehaviorSanitizer (Linux, macOS)
    include_dirs: tuple[str, ...] = ()  # -I folders found by find_include_dirs


# Before a standard is final, GCC only accepts its draft name.
# (standard, first GCC major version that knows the final name, draft name)
_DRAFT_NAMES = [
    ("c23", 14, "c2x"),
    ("c++26", 14, "c++2c"),
    ("c++23", 11, "c++2b"),
    ("c++20", 10, "c++2a"),
    ("c17", 8, "c11"),
]


# First GCC major version that accepts each standard under any name.
_MIN_GCC = {"c23": 9, "c++26": 14, "c++23": 11, "c++20": 8}


def supported_standards(language: str, major: int) -> list[str]:
    """Standards the installed GCC can compile. major=0 means unknown: show all."""
    return [s for s in STANDARDS[language] if not major or major >= _MIN_GCC.get(s, 0)]


def std_flag(opts: BuildOptions) -> str:
    std = opts.standard
    if std not in STANDARDS[opts.language]:
        std = DEFAULT_STANDARD[opts.language]
    if opts.gcc_major:
        for final, since, draft in _DRAFT_NAMES:
            if std == final and opts.gcc_major < since:
                std = draft
    if opts.gnu:
        std = "gnu" + std[1:]      # c17 -> gnu17, c++20 -> gnu++20
    return f"-std={std}"


def compiler_name(language: str) -> str:
    return {"c": "gcc", "cpp": "g++"}.get(language) or dlang.default_name()


def _versioned_gcc(name: str, folders: list[Path]) -> str | None:
    """Highest versioned GCC in `folders`, e.g. g++-15. Homebrew installs GCC this way
    because on macOS plain `gcc` and `g++` are Apple Clang."""
    best: tuple[int, str] | None = None
    for folder in folders:
        if not folder.is_dir():
            continue
        for path in folder.glob(f"{name}-[0-9]*"):
            suffix = path.name[len(name) + 1:]
            if suffix.isdigit() and (best is None or int(suffix) > best[0]):
                best = (int(suffix), str(path))
    return best[1] if best else None


def find_compiler(language: str) -> str | None:
    if language == "d":
        return dlang.find_compiler()
    name = compiler_name(language)
    if system.IS_MAC:
        found = _versioned_gcc(name, system.extra_bin_dirs())
        if found:
            return found
    return system.find_tool(name)


@dataclass
class CompilerInfo:
    path: str | None
    version: str | None
    is_clang: bool        # True when "gcc" is really Clang (the macOS default)
    name: str = "GCC"     # "GCC", or "GDC", "LDC", "DMD" for D

    def title(self) -> str:
        """'GCC 15.2.0', 'DMD 2.114.0'."""
        return f"{self.name} {self.version or ''}".strip()


def compiler_info(language: str = "cpp") -> CompilerInfo:
    exe = find_compiler(language)
    if not exe:
        return CompilerInfo(None, None, False)
    env = system.toolchain_env()
    _, banner = system.run_capture([exe, "--version"], env=env)
    if language == "d" and dlang.family(exe) != dlang.GDC:
        return CompilerInfo(exe, dlang.parse_version(banner), False, dlang.FAMILY_NAME[dlang.family(exe)])
    if "clang" in banner.lower():
        return CompilerInfo(exe, system.first_line(banner), True)
    rc, out = system.run_capture([exe, "-dumpfullversion"], env=env)
    return CompilerInfo(exe, out.strip() if rc == 0 else None, False, "GDC" if language == "d" else "GCC")


def missing_compiler(language: str) -> str:
    """What to say when `language` has no compiler: its name and the pack that installs it."""
    what = "no D compiler (gdc, ldc2 or dmd)" if language == "d" else compiler_name(language)
    return f"{what} not found. Install the {LANGUAGES[language].pack} in the setup app."


def compiler_version(language: str = "cpp") -> str | None:
    info = compiler_info(language)
    return None if info.is_clang else info.version


def gcc_major(version: str | None) -> int:
    try:
        return int((version or "").split(".")[0])
    except ValueError:
        return 0


def collect_sources(main: Path, whole_folder: bool) -> list[Path]:
    """The file itself, or every source file of the same language in its folder."""
    if not whole_folder:
        return [main]
    exts = LANGUAGES[detect_language(main) or "cpp"].extensions
    files = sorted(p for p in main.parent.iterdir() if p.is_file() and p.suffix.lower() in exts)
    return files or [main]



# ------------------------------------------------------------------ include folders
# A course or project often keeps shared headers next to the exercises:
#     course/common/kutil.hpp      course/ex01/exercise.cpp: #include "kutil.hpp"
# CMake adds -Icommon; a one-file build does not. find_include_dirs reads the quoted
# #include lines and looks for each missing header in the folders around the file.

_QUOTED_INCLUDE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.M)
_SKIP_DIRS = {"build", "dist", ".git", ".svn", ".vs", ".vscode", ".idea", "node_modules", "__pycache__",
              ".cache", "out", "cmake-build-debug", "cmake-build-release", "venv", ".venv"}
_PROJECT_MARKERS = ("CMakeLists.txt", ".git", "Makefile", "meson.build", ".clangd", "compile_flags.txt")
_HEADER_EXTENSIONS = languages.HEADER_EXTENSIONS - set(languages.D.headers) | {".inc"}


def _quoted_includes(path: Path) -> list[str]:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read(400_000)
    except OSError:
        return []
    return _QUOTED_INCLUDE.findall(text)


def _search_roots(folder: Path, levels: int) -> list[Path]:
    """The folder and its parents, up to the project root (a CMakeLists.txt, .git, ...)
    or `levels` steps up, whichever comes first. Never the home folder or a drive root."""
    roots, here = [], folder
    home = Path.home()
    for _ in range(levels + 1):
        if here == home or here.parent == here:
            break
        roots.append(here)
        if any((here / m).exists() for m in _PROJECT_MARKERS):
            break
        here = here.parent
    return roots


def _header_index(roots: list[Path], max_depth: int = 4, max_files: int = 20_000) -> dict[str, list[Path]]:
    """Header file name -> the files with that name under `roots` (shallow, bounded walk)."""
    index: dict[str, list[Path]] = {}
    seen_dirs: set[Path] = set()
    count = 0
    for root in roots:
        base_depth = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root):
            here = Path(dirpath)
            if here in seen_dirs:
                dirnames[:] = []
                continue
            seen_dirs.add(here)
            if len(here.parts) - base_depth >= max_depth:
                dirnames[:] = []
            dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS and not d.startswith("."))
            for name in filenames:
                if Path(name).suffix.lower() in _HEADER_EXTENSIONS:
                    index.setdefault(name.lower(), []).append(here / name)
                    count += 1
            if count > max_files:
                return index
    return index


_INCLUDE_CACHE: dict[tuple, tuple[float, list[Path]]] = {}
_INCLUDE_CACHE_SECONDS = 20.0


def find_include_dirs(sources: list[Path], levels: int = 2) -> list[Path]:
    """find_include_dirs_uncached, remembered while the sources are unchanged (for up to
    20 s, so a header added to common/ is still noticed). The launcher asks on every keystroke."""
    import time
    key_parts = []
    for src in sources:
        try:
            key_parts.append((str(src), Path(src).stat().st_mtime_ns))
        except OSError:
            key_parts.append((str(src), 0))
    key = (tuple(key_parts), levels)
    now = time.monotonic()
    hit = _INCLUDE_CACHE.get(key)
    if hit and now - hit[0] < _INCLUDE_CACHE_SECONDS:
        return list(hit[1])
    dirs = find_include_dirs_uncached(sources, levels)
    if len(_INCLUDE_CACHE) > 64:
        _INCLUDE_CACHE.clear()
    _INCLUDE_CACHE[key] = (now, dirs)
    return list(dirs)


def find_include_dirs_uncached(sources: list[Path], levels: int = 2) -> list[Path]:
    """Folders to pass as -I so that every quoted #include of `sources` (and of the
    headers they pull in) is found. Empty when everything is already next to the file.

    A header is looked for in the folders around the first source: its parents up to
    the project root, and their subfolders (common/, include/, ...). When a name exists
    in several places, the copy closest to the source wins."""
    if not sources:
        return []
    main = Path(sources[0]).resolve()
    found: list[Path] = []
    index: dict[str, list[Path]] | None = None
    queue = [Path(s).resolve() for s in sources]
    done: set[Path] = set()
    while queue:
        current = queue.pop(0)
        if current in done or len(done) > 200:
            continue
        done.add(current)
        for name in _quoted_includes(current):
            rel = Path(name)
            hit = next((d / rel for d in (current.parent, main.parent, *found) if (d / rel).is_file()), None)
            if hit is None:
                if index is None:
                    index = _header_index(_search_roots(main.parent, levels))
                candidates = [c for c in index.get(rel.name.lower(), [])
                              if c.name == rel.name and c.as_posix().endswith(rel.as_posix())]
                if not candidates:
                    continue
                # Closest to the source: the most shared leading folders, then the shortest path.
                def score(c: Path) -> tuple[int, int]:
                    shared = len(os.path.commonpath([c.parent, main.parent]).split(os.sep))
                    return (-shared, len(c.parts))
                hit = min(candidates, key=score)
                folder = hit
                for _ in rel.parts:
                    folder = folder.parent
                if folder not in found:
                    found.append(folder)
            queue.append(hit.resolve())
    return found


def include_flags(opts: BuildOptions) -> list[str]:
    return [f"-I{d}" for d in opts.include_dirs]


def find_d_modules(sources: list[Path], levels: int = 2) -> tuple[list[Path], list[Path]]:
    """(files, folders): the D modules of the project that `sources` import. They are found the
    way headers are: around the first source, up to the project root."""
    if not sources:
        return [], []
    return dlang.local_modules(sources, _search_roots(Path(sources[0]).resolve().parent, levels))


def output_path(main: Path) -> Path:
    suffix = ".exe" if system.IS_WINDOWS else ""
    return main.parent / "build" / (main.stem + suffix)


def split_flags(text: str) -> list[str]:
    if not text.strip():
        return []
    if system.IS_WINDOWS:
        # posix=False keeps backslashes in Windows paths; strip quotes afterwards.
        return [t[1:-1] if len(t) > 1 and t[0] == t[-1] == '"' else t for t in shlex.split(text, posix=False)]
    return shlex.split(text)


def sanitizers_supported() -> bool:
    """MinGW GCC on Windows ships no AddressSanitizer runtime; Linux and macOS GCC do."""
    return not system.IS_WINDOWS


def option_problems(language: str, compiler: str | None = None) -> dict[str, str]:
    """The switches that do nothing for `language` here, and why: {"gnu": "D has no ..."}.
    The launcher greys them out; effective_options drops them."""
    out: dict[str, str] = {}
    if not sanitizers_supported():
        out["sanitize"] = ("Not available on Windows." if language == "d" else
                           "Not available with MinGW GCC on Windows: use 'Stop on undefined behaviour'.")
    if system.IS_MAC:
        out["static"] = "macOS does not allow fully static programs."
    if language == "d":
        out["gnu"] = "D has no GNU variant."
        out["ub_trap"] = "Not needed: D checks array bounds itself, and its integers wrap by definition."
        family = dlang.family(compiler or dlang.default_name())
        if family == dlang.DMD:
            out["sanitize"] = "DMD has no AddressSanitizer. D checks array bounds itself."
        elif family == dlang.GDC:
            # Checked with GDC 15: D's runtime fails a check of AddressSanitizer's when any program
            # ends (and, unless globals are left out, crashes before main).
            out["sanitize"] = "D's runtime does not work with GDC's AddressSanitizer. D checks array bounds itself."
        if system.IS_WINDOWS:
            out["static"] = "D's library is always inside the executable on Windows."
    return out


def effective_options(opts: BuildOptions, compiler: str | None = None) -> BuildOptions:
    """`opts` without the switches that mean nothing for its language and compiler."""
    return replace(opts, **{key: False for key in option_problems(opts.language, compiler)})


def sanitizer_env(base: dict | None = None) -> dict:
    """Environment for a sanitized program: stop at the first error, print readable reports.
    detect_leaks is off on macOS, where LeakSanitizer is not supported by GCC."""
    env = dict(base if base is not None else system.toolchain_env())
    env.setdefault("ASAN_OPTIONS", "abort_on_error=0:halt_on_error=1:detect_leaks="
                   + ("0" if system.IS_MAC else "1") + ":print_summary=1")
    env.setdefault("UBSAN_OPTIONS", "print_stacktrace=1:halt_on_error=1")
    return env


def build_command(compiler: str, sources: list[Path], output: Path, opts: BuildOptions) -> list[str]:
    if opts.language == "d":
        return dlang.build_command(compiler, sources, output, effective_options(opts, compiler),
                                   split_flags(opts.extra_flags))
    cmd = [compiler, std_flag(opts), opts.optimisation]
    if opts.debug:
        cmd.append("-g")
    if opts.warnings:
        cmd += ["-Wall", "-Wextra", "-Wpedantic"]
    if opts.werror:
        cmd.append("-Werror")
    sanitize = opts.sanitize and sanitizers_supported()
    if sanitize:
        # Out-of-bounds accesses, use after free, leaks (Linux) and undefined behaviour are
        # reported with the line that caused them. The report replaces the bare trap below.
        cmd += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
    elif opts.ub_trap:
        # Undefined behaviour stops the program instead of silently continuing.
        # The trap form needs no runtime library, so it works with MinGW.
        cmd += ["-fsanitize=undefined", "-fsanitize-undefined-trap-on-error"]
    if opts.static and not sanitize:             # the sanitizer runtimes cannot be linked statically
        cmd.append("-static")
    elif opts.static_runtime:
        cmd.append("-static-libgcc")
        if opts.language == "cpp":
            cmd.append("-static-libstdc++")
    if opts.strip and not system.IS_MAC:       # Apple's linker rejects -s
        cmd.append("-s")
    cmd.append("-fdiagnostics-color=never")
    cmd += include_flags(opts)
    cmd += split_flags(opts.extra_flags)
    cmd += [str(s) for s in sources]
    cmd += ["-o", str(output)]
    if opts.language == "c" and not system.IS_WINDOWS:
        cmd.append("-lm")
    return cmd


# ------------------------------------------------------------------ rebuild check
# After a build, the launcher writes build/<name>.stamp.json with the exact command
# line, the compiler version and every header the sources include. The next run
# rebuilds when any of these changed, not only when a source file is newer.

def stamp_path(output: Path) -> Path:
    return output.parent / (output.name + ".stamp.json")


def dependency_command(compiler: str, sources: list[Path], opts: BuildOptions) -> list[str]:
    """GCC command that lists the user headers the sources include (-MM skips system headers)."""
    return [compiler, std_flag(opts), *include_flags(opts), *split_flags(opts.extra_flags), "-MM",
            *[str(s) for s in sources]]


def parse_depfile(text: str) -> list[str]:
    """Dependencies from GCC's make-style -MM output.

    Handles line continuations, escaped spaces and Windows drive letters
    ("C:\\x\\a.h" has a colon that is not the rule separator)."""
    deps: list[str] = []
    joined = text.replace("\\\r\n", " ").replace("\\\n", " ")
    for rule in joined.splitlines():
        # The target ends at the first ": " (or ":" at end of line); "C:" is followed by a slash.
        sep = rule.find(": ")
        if sep < 0:
            if rule.rstrip().endswith(":"):
                continue
            sep = rule.find(":")
            if sep < 0:
                continue
        rest = rule[sep + 1:]
        token, i = "", 0
        while i < len(rest):
            ch = rest[i]
            if ch == "\\" and i + 1 < len(rest) and rest[i + 1] == " ":
                token += " "
                i += 2
                continue
            if ch in " \t":
                if token:
                    deps.append(token)
                token = ""
            else:
                token += ch
            i += 1
        if token:
            deps.append(token)
    seen: set[str] = set()
    return [d for d in deps if not (d in seen or seen.add(d))]


def write_stamp(output: Path, cmd: list[str], compiler_version: str | None, deps: list[str]) -> None:
    data = {"command": [str(c) for c in cmd], "compiler": compiler_version or "", "deps": deps}
    try:
        stamp_path(output).write_text(json.dumps(data, indent=1), encoding="utf-8")
    except OSError:
        pass


def needs_build(output: Path, cmd: list[str], compiler_version: str | None, sources: list[Path]) -> tuple[bool, str]:
    """(rebuild?, reason). Rebuilds when the output is missing, the command or the
    compiler changed, or any source or included header is newer than the output."""
    if not output.exists():
        return True, "no executable yet"
    try:
        stamp = json.loads(stamp_path(output).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True, "no record of the last build"
    if stamp.get("command") != [str(c) for c in cmd]:
        return True, "build options changed"
    if stamp.get("compiler", "") != (compiler_version or ""):
        return True, "compiler changed"
    built_at = output.stat().st_mtime
    for dep in [*map(str, sources), *stamp.get("deps", [])]:
        p = Path(dep)
        if not p.exists():
            return True, f"{p.name} is gone"
        if p.stat().st_mtime > built_at:
            return True, f"{p.name} changed"
    return False, "up to date"


def windows_script(cmd: list[str]) -> str:
    """Batch file that runs a command in its own console, shows the exit code and waits.

    Every argument is quoted, so & | < > ^ are literal; % is doubled because
    cmd expands it even inside quotes."""
    def quote(a: str) -> str:
        q = subprocess.list2cmdline([a])
        if not q.startswith('"'):
            q = f'"{q}"'
        return q.replace("%", "%%")
    line = " ".join(quote(str(a)) for a in cmd)
    return "\r\n".join(["@echo off", line, "echo.", "echo [exit code %errorlevel%]", "pause", ""])


def windows_run_script(exe: Path, args: list[str]) -> str:
    return windows_script([str(exe), *args])


# ------------------------------------------------------------------ run modes
# What F5 does. Each mode is (key, menu text, short button text, explanation).
RUN_MODES = [
    ("here", "Run here", "Run",
     "Builds if needed and runs in the Output panel. The Input box is sent to stdin."),
    ("terminal", "Run in a terminal", "Run",
     "Runs in its own terminal window. Use it for programs that ask for input as they go (scanf, std::cin, readln)."),
    ("exe", "Make a standalone executable", "Make exe",
     "Builds an optimised, stripped executable into dist/, without running it. "
     "Statically linked, so it runs on another computer without the compiler."),
    ("exe_run", "Make a standalone executable and run it", "Make exe and run",
     "Builds the standalone executable into dist/, then starts it in a terminal on its own, "
     "outside the DevKit, the way someone double-clicking it would."),
    ("tests", "Test all samples", "Test all",
     "Runs every sample next to the file (<name>.in / .out, <name>.2.in..., a tests/ or samples/ folder) "
     "and gives each a verdict: accepted, wrong answer, time limit exceeded or runtime error."),
    ("check", "Check against expected output", "Check",
     "Runs with the Input box (or <name>.in) and compares what it prints with the Expected output box "
     "(or <name>.out / <name>.ans), like an online judge."),
    ("bench", "Benchmark (time several runs)", "Benchmark",
     "Runs the program several times with its output hidden, then shows the fastest, median and slowest run."),
    ("compare", "Compare optimisation levels", "Compare",
     "Builds the program at -O0, -O2 and -O3, runs each several times with the Input box, and shows "
     "how much faster and bigger each level is."),
    ("debug", "Debug in a terminal (GDB / LLDB)", "Debug",
     "Builds a -O0 -g copy into build/ and opens it in the debugger in a terminal. "
     "Type run, break main, next, print x."),
    ("asm", "Show assembly", "Assembly",
     "Compiles the file to assembly (nothing runs) and shows it with each source line above its "
     "instructions. Choose -O2 to see what the optimiser really makes of your code."),
    ("vec", "Vectorisation report", "Vec report",
     "Asks GCC which loops it turned into SIMD instructions (4 or 8 numbers at once) and why the "
     "others were not. Uses -O3 if you chose less. Nothing runs."),
]
NO_RUN_MODES = ("asm", "vec")
MODE_KEYS = [m[0] for m in RUN_MODES]
MODE_TEXT = {m[0]: m[1] for m in RUN_MODES}
MODE_BUTTON = {m[0]: m[2] for m in RUN_MODES}
MODE_HELP = {m[0]: m[3] for m in RUN_MODES}
# One line under the menu; MODE_HELP is the tooltip.
MODE_SHORT = {
    "here": "Output panel; the Input box goes to stdin.",
    "terminal": "Its own window, for input typed as it goes.",
    "exe": "Optimised, static, into dist/. Nothing runs.",
    "exe_run": "Into dist/, then started on its own.",
    "tests": "Every <name>.in / .out sample, with a verdict.",
    "check": "Compares the output with the expected one.",
    "bench": "Several runs, output hidden: fastest, median, slowest.",
    "compare": "Timed at -O0, -O2 and -O3.",
    "debug": "A -O0 -g copy in GDB / LLDB.",
    "asm": "Each source line above its instructions.",
    "vec": "Which loops became SIMD, and why not the others.",
}


def standalone_options(opts: BuildOptions) -> BuildOptions:
    """Options for an executable meant to leave the DevKit: optimised, no debug data,
    stripped, and linked so it does not need GCC's DLLs or shared libraries.
    macOS forbids fully static programs, so only the GCC runtime is linked in there."""
    return replace(opts, optimisation="-O2", debug=False, ub_trap=False, werror=False, sanitize=False,
                   static=not system.IS_MAC, static_runtime=system.IS_MAC, strip=True)


def standalone_note(language: str) -> str:
    """What to say about a standalone executable once it is made."""
    if system.IS_MAC:
        return ("note: macOS does not allow fully static programs; the compiler's own libraries are linked in, "
                "the system libraries come from macOS itself.")
    if language == "d" and system.IS_WINDOWS:
        return ("D's library is linked in: it runs on another Windows PC without a D compiler. It may need "
                "Microsoft's Visual C++ runtime (vcruntime140.dll), which most PCs already have.")
    if language == "d":
        return ("D's library is linked in: it runs on another computer with the same system (and a C library "
                "at least as recent), without a D compiler.")
    return "It is statically linked: it runs on another computer with the same system, without GCC."


def standalone_path(main: Path) -> Path:
    suffix = ".exe" if system.IS_WINDOWS else ""
    return main.parent / "dist" / (main.stem + suffix)


def debug_options(opts: BuildOptions) -> BuildOptions:
    """Options a debugger works best with: no optimisation, full debug data, dynamic linking."""
    return replace(opts, optimisation="-O0", debug=True, static=False, static_runtime=False, strip=False)


def debug_path(main: Path) -> Path:
    suffix = ".exe" if system.IS_WINDOWS else ""
    return main.parent / "build" / (main.stem + "-debug" + suffix)


def is_dmd(language: str, compiler: str) -> bool:
    return language == "d" and dlang.family(compiler) == dlang.DMD


def mode_problem(mode: str, language: str, compiler: str) -> str | None:
    """Why a run mode cannot work with this language and compiler, or None when it can."""
    if language != "d":
        return None
    name = dlang.FAMILY_NAME[dlang.family(compiler)]
    if mode == "vec" and dlang.family(compiler) != dlang.GDC:
        return f"the vectorisation report comes from GCC, and D is compiled with {name} here. Install GDC to get it."
    if mode == "debug" and system.IS_WINDOWS:
        return (f"{name} writes debug data in Microsoft's format (PDB) on Windows, which GDB cannot read. "
                f"Open the project in VS Code with the C/C++ extension (debugger type cppvsdbg) instead.")
    return None


def debugger_tip(language: str) -> str:
    """The first commands to try once the debugger is open."""
    start = "break _Dmain" if language == "d" else "break main"
    return f"Try: {start}, run, next, print <variable>, continue, quit."


def assembly_options(opts: BuildOptions) -> BuildOptions:
    """-g is needed for the .loc lines that map instructions back to source lines."""
    return replace(opts, debug=True, static=False, static_runtime=False, strip=False, werror=False, sanitize=False)


def assembly_path(main: Path) -> Path:
    return main.parent / "build" / (main.stem + ".s")


def intel_syntax_ok() -> bool:
    """-masm=intel exists only for x86 targets (not for Apple Silicon or ARM Linux)."""
    import platform
    return platform.machine().lower() in ("x86_64", "amd64", "i386", "i686", "x86")


def assembly_command(compiler: str, source: Path, output: Path, opts: BuildOptions) -> list[str]:
    """Compile one file to assembly: build_command's flags, then -S instead of linking."""
    cmd = build_command(compiler, [source], output, assembly_options(opts))
    cmd = [c for c in cmd if c not in ("-lm",)]
    if is_dmd(opts.language, compiler) or opts.language == "d" and dlang.family(compiler) == dlang.LDC:
        return cmd[:1] + dlang.assembly_flags(compiler) + cmd[1:]
    extra = ["-S", "-fno-asynchronous-unwind-tables"]
    if intel_syntax_ok():
        extra.append("-masm=intel")              # mov eax, 1  rather than  movl $1, %eax
    return cmd[:1] + extra + cmd[1:]


def vectorise_options(opts: BuildOptions) -> BuildOptions:
    opt = opts.optimisation if opts.optimisation in ("-O3", "-Ofast") else "-O3"
    return replace(opts, optimisation=opt, debug=False, static=False, static_runtime=False, strip=False,
                   werror=False, sanitize=False)


def vectorise_path(source: Path) -> Path:
    return source.parent / "build" / (source.stem + ".vec.o")


def vectorise_command(compiler: str, source: Path, opts: BuildOptions) -> list[str]:
    """Compile (no link) with GCC's loop vectorisation report on stderr; the object is thrown away."""
    cmd = build_command(compiler, [source], vectorise_path(source), vectorise_options(opts))
    cmd = [c for c in cmd if c not in ("-lm",)]
    return cmd[:1] + ["-c", "-fopt-info-vec-optimized", "-fopt-info-vec-missed"] + cmd[1:]


def find_debugger() -> str | None:
    """GDB, or LLDB on macOS where GDB does not run on Apple Silicon."""
    names = ("lldb", "gdb") if system.IS_MAC else ("gdb",)
    return next((p for p in map(system.find_tool, names) if p), None)


def debugger_command(debugger: str, exe: Path, args: list[str]) -> list[str]:
    if Path(debugger).name.lower().startswith("lldb"):
        return [debugger, "--", str(exe), *args]
    return [debugger, "-q", "--args", str(exe), *args]


def sample_files(main: Path) -> tuple[Path | None, Path | None]:
    """<name>.in and <name>.out (or .ans) next to the source, the usual judge layout."""
    folder, stem = main.parent, main.stem
    inp = folder / f"{stem}.in"
    out = next((p for p in (folder / f"{stem}.out", folder / f"{stem}.ans") if p.is_file()), None)
    return (inp if inp.is_file() else None), out


def _judge_lines(text: str) -> list[str]:
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def compare_output(actual: str, expected: str) -> tuple[bool, str]:
    """(matches?, explanation). Like most judges, ignores spaces at line ends, blank lines,
    Windows line endings and pasted oddities (non-breaking spaces, a BOM). An answer that only
    differs in spacing between the same words (USACO's and Codeforces' checkers accept it)
    matches too, and the explanation says so."""
    got, want = _judge_lines(clean_text(actual)), _judge_lines(clean_text(expected))
    if got == want:
        return True, f"output matches ({len(want)} line{'s' if len(want) != 1 else ''})"
    if got and want and " ".join(got).split() == " ".join(want).split():
        return True, f"output matches ({len(want)} line{'s' if len(want) != 1 else ''}, ignoring spacing and blank lines)"
    if not got:
        return False, f"the program printed nothing, {len(want)} line{'s' * (len(want) != 1)} expected"
    for i, (g, w) in enumerate(zip(got, want), start=1):
        if g != w:
            return False, f"line {i} differs: expected {w!r}, got {g!r}"
    if len(got) < len(want):
        return False, f"output stops after {len(got)} lines, {len(want)} expected (next: {want[len(got)]!r})"
    return False, f"{len(got) - len(want)} extra line(s) after the expected {len(want)} (first: {got[len(want)]!r})"


def output_diff(actual: str, expected: str, limit: int = 6) -> list[str]:
    """The first lines that differ, one under the other, for a Wrong answer:
         line 3   expected  1
                  got       2
    Lines are numbered as in the expected output; blank lines are skipped on both sides."""
    got = [ln for ln in _judge_lines(clean_text(actual)) if ln]
    want = [ln for ln in _judge_lines(clean_text(expected)) if ln]
    rows: list[str] = []
    shown = 0
    for i in range(max(len(got), len(want))):
        g = got[i] if i < len(got) else None
        w = want[i] if i < len(want) else None
        if g == w:
            continue
        if shown == limit:
            rows.append("  ...")
            break
        shown += 1
        rows.append(f"  line {i + 1:<4} expected  {w if w is not None else '(nothing more)'}")
        rows.append(f"  {'':<9} got       {g if g is not None else '(nothing more)'}")
    return rows


# --------------------------------------------------------- pasted input
# Characters a web page or a PDF puts in copied text that scanf, cin and readf do not take for spaces.
_SPACES = dict.fromkeys(map(ord, "\u00a0\u2007\u202f\u2009\u2002\u2003\u2004\u2005\u2006\u2008\u200a\u3000"), " ")
_INVISIBLE = dict.fromkeys(map(ord, "\ufeff\u200b\u200c\u200d\u2060\u00ad"), None)
_LINE_BREAKS = {ord("\u2028"): "\n", ord("\u2029"): "\n", ord("\x85"): "\n"}
_DASHES = {0x2212: "-"}                   # a minus sign (−5) copied from a statement typeset as maths
_CLEAN = {**_SPACES, **_INVISIBLE, **_LINE_BREAKS, **_DASHES}


def clean_text(text: str) -> str:
    """Text as a judge's file would hold it: Unix line ends, no BOM or zero-width characters,
    non-breaking and other wide spaces turned into plain ones, the minus sign − into '-'."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text if text.isascii() else text.translate(_CLEAN)


def clean_input(text: str) -> str:
    """What the Input box sends to the program: clean_text, spaces at line ends dropped, blank
    lines at the start and the end dropped, and one final newline, so the last number is read
    even by a program that waits for the end of the line. Blank lines inside are kept: a
    program that reads lines (getline, fgets) may count them."""
    lines = [ln.rstrip() for ln in clean_text(text).split("\n")]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines) + "\n" if lines else ""


def clean_input_bytes(data: bytes) -> bytes:
    """A sample file as the program should read it: without the BOM Notepad may save at its
    start (cin >> n fails on it), with Unix line ends, the pasted oddities of clean_text
    removed and a final newline. A file that is not UTF-8 text is left as it is."""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    if not data.isascii() or b"\r" in data:
        try:
            data = clean_text(data.decode("utf-8")).encode("utf-8")
        except UnicodeDecodeError:            # Windows-1252 or Latin-1: 0xA0 is their non-breaking space
            data = data.replace(b"\r\n", b"\n").replace(b"\xa0", b" ")
    if data and not data.endswith(b"\n"):
        data += b"\n"
    return data


# --------------------------------------------------------- file input and output (USACO)
@dataclass(frozen=True)
class FileIO:
    """The files a program reads and writes instead of stdin and stdout, as USACO asked
    until 2020 (freopen("paint.in", "r", stdin)) and many courses still do."""
    input: str | None = None
    output: str | None = None

    def __bool__(self) -> bool:
        return bool(self.input or self.output)


_COMMENT_OR_STRING = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)


def _strip_comments(code: str, language: str = "cpp") -> str:
    if language == "d":
        return dlang.strip_noise(code, keep_strings=True)
    return _COMMENT_OR_STRING.sub(lambda m: m.group(0) if m.group(0)[0] in "\"'" else " ", code)


def _active_code(code: str, defines: set[str]) -> str:
    """The lines the preprocessor keeps, for the simple conditions around file input:
    #ifdef / #ifndef NAME, #if defined(NAME), #if 0 / 1, #else, #elif, #endif.
    A condition it cannot judge counts as true. ONLINE_JUDGE and the like are not defined here."""
    out: list[str] = []
    stack: list[list[bool]] = []          # [this branch active, a branch already taken]

    def judge(cond: str) -> bool:
        cond = cond.strip()
        m = re.fullmatch(r"(!?)\s*defined\s*\(?\s*(\w+)\s*\)?", cond)
        if m:
            return (m.group(2) in defines) != bool(m.group(1))
        if re.fullmatch(r"\d+", cond):
            return int(cond) != 0
        return True
    for line in code.split("\n"):
        s = line.strip()
        m = re.match(r"#\s*(ifdef|ifndef|if|elif|else|endif)\b(.*)", s)
        if m:
            kind, rest = m.groups()
            if kind in ("ifdef", "ifndef", "if"):
                name = rest.strip().split()[0] if rest.strip() else ""
                val = ((name in defines) if kind == "ifdef" else (name not in defines) if kind == "ifndef"
                       else judge(rest))
                stack.append([val, val])
            elif stack and kind == "elif":
                val = not stack[-1][1] and judge(rest)
                stack[-1] = [val, stack[-1][1] or val]
            elif stack and kind == "else":
                stack[-1] = [not stack[-1][1], True]
            elif stack and kind == "endif":
                stack.pop()
            continue
        if all(active for active, _ in stack):
            out.append(line)
    return "\n".join(out)


_NAME = r'"([^"\n]+)"'
_IN_PATTERNS = [
    rf'\bfreopen\s*\(\s*{_NAME}\s*,\s*"r[^"]*"\s*,\s*stdin\s*\)',
    rf'\b(?:std\s*::\s*)?(?:ifstream|fstream)\s+\w+\s*[({{]\s*{_NAME}',
    rf'\bfopen\s*\(\s*{_NAME}\s*,\s*"r[^"]*"\s*\)',
    rf'\.open\s*\(\s*{_NAME}\s*[,)]',                           # fin.open("paint.in")
]
_OUT_PATTERNS = [
    rf'\bfreopen\s*\(\s*{_NAME}\s*,\s*"[wa][^"]*"\s*,\s*stdout\s*\)',
    rf'\b(?:std\s*::\s*)?ofstream\s+\w+\s*[({{]\s*{_NAME}',
    rf'\bfopen\s*\(\s*{_NAME}\s*,\s*"[wa][^"]*"\s*\)',
]
# D: stdin.reopen("paint.in", "r"), stdin = File("paint.in"), auto f = File("paint.out", "w")
_D_IN_PATTERNS = [rf'\bstdin\s*\.\s*reopen\s*\(\s*{_NAME}', rf'\bFile\s*\(\s*{_NAME}\s*(?:,\s*"r[^"]*"\s*)?\)']
_D_OUT_PATTERNS = [rf'\bstdout\s*\.\s*reopen\s*\(\s*{_NAME}', rf'\bFile\s*\(\s*{_NAME}\s*,\s*"[wa][^"]*"\s*\)']


def detect_file_io(source: str, flags: str = "", language: str = "cpp") -> FileIO:
    """Which file the program reads instead of stdin, and which it writes instead of stdout.

    Finds freopen("x.in", "r", stdin), ifstream fin("x.in"), fopen("x.in", "r") and their
    output twins, and the USACO Guide's setIO("x") (freopen((s + ".in").c_str(), ...)).
    Commented-out lines, and lines inside #ifdef LOCAL when -DLOCAL is not among `flags`, do not
    count; inside #ifndef ONLINE_JUDGE they do (that macro is only defined on the judge)."""
    defines = set(re.findall(r"-D\s*(\w+)", flags))
    code = _active_code(_strip_comments(source, language), defines)

    def first(patterns: list[str], kind: str) -> str | None:
        hits = []
        for pat in patterns:
            for m in re.finditer(pat, code):
                name = m.group(1)
                if kind == "in" and name.endswith((".out", ".ans")):
                    continue                          # fin.open("x.out") reading back its own output
                if kind == "in" and pat.startswith(r"\.open") and not name.endswith((".in", ".txt", ".dat")):
                    continue
                hits.append((m.start(), name))
        return min(hits)[1] if hits else None
    inp = first(_IN_PATTERNS + _D_IN_PATTERNS * (language == "d"), "in")
    out = first(_OUT_PATTERNS + _D_OUT_PATTERNS * (language == "d"), "out")
    if not inp and not out and re.search(r'[+~]\s*"\.in"', code):         # D joins strings with ~
        # setIO("paint"): a function builds the names. Take the string passed to a function that
        # takes a string, and that is called with a plain name.
        for m in re.finditer(r'\b(\w+)\s*\(\s*"([\w\-]+)"\s*\)', code):
            fn, stem = m.groups()
            if re.search(rf'\b{fn}\s*\(\s*(?:const\s+)?(?:std\s*::\s*)?(?:string|char\s*(?:const\s*)?\*)', code):
                inp = f"{stem}.in"
                out = f"{stem}.out" if re.search(r'[+~]\s*"\.out"', code) else None
                break
    return FileIO(inp, out)


def file_io_for(main: Path, flags: str = "") -> FileIO:
    try:
        return detect_file_io(main.read_text(encoding="utf-8", errors="replace"), flags,
                              detect_language(main) or "cpp")
    except OSError:
        return FileIO()


def io_folder(main: Path) -> Path:
    """Where a program that reads and writes files runs: build/files/<name>/ next to it, so its
    answer never overwrites a <name>.out kept as the expected output, and the folder stays clean."""
    return main.parent / "build" / "files" / main.stem


def _plain_name(name: str) -> bool:
    return bool(name) and Path(name).name == name and not Path(name).is_absolute()


def stage_input(io: FileIO, main: Path, data: bytes | None) -> tuple[Path | None, str]:
    """Before a run of a program with file input/output: the folder to run it in, with `data`
    (the Input box, a sample) written to the file it reads. With no data, <input> next to the
    source is copied there. With neither, the program would read nothing (cin >> n fails and n
    is garbage, often an endless loop), so (None, why) is returned and it is not run.
    A name with a folder in it ("../data/x.in") is left to the program: it runs next to its source."""
    if not io:
        return main.parent, ""
    if not all(_plain_name(n) for n in (io.input, io.output) if n):
        return main.parent, ""
    folder = io_folder(main)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if io.output:
            remove_output_file(io, folder)            # an old answer must not pass for this run's
        if not io.input:
            return folder, ""
        target = folder / io.input
        if data is not None and data.strip():
            target.write_bytes(data)
            return folder, f"Input box → {io.input}"
        beside = main.parent / io.input
        if beside.is_file():
            target.write_bytes(clean_input_bytes(beside.read_bytes()))
            return folder, f"Input from {io.input}"
    except OSError as exc:
        return None, f"cannot prepare {folder}: {exc}"
    return None, (f"the program reads its input from {io.input} (freopen or ifstream), not from the keyboard, "
                  f"and there is no {io.input} next to {main.name}. Type the input in the Input box: it is "
                  f"written to {io.input} for the run.")


def read_output_file(io: FileIO, folder: Path) -> str | None:
    """After a run: what the program wrote to its output file (None: it wrote none)."""
    if not io.output:
        return None
    try:
        return (folder / io.output).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def remove_output_file(io: FileIO, folder: Path) -> None:
    if io.output:
        try:
            (folder / io.output).unlink()
        except OSError:
            pass


def timing_summary(times: list[float]) -> str:
    """'fastest 1.20 ms · median 1.31 ms · mean 1.35 ms · slowest 1.90 ms'"""
    def fmt(t: float) -> str:
        return f"{t * 1000:.2f} ms" if t < 1 else f"{t:.3f} s"
    return (f"fastest {fmt(min(times))}  ·  median {fmt(statistics.median(times))}  ·  "
            f"mean {fmt(statistics.fmean(times))}  ·  slowest {fmt(max(times))}")


# Windows crash codes, translated so a crash is not just a big number.
_NTSTATUS = {
    0xC0000005: "access violation: reading or writing memory you do not own (bad pointer, out-of-bounds index)",
    0xC00000FD: "stack overflow: usually infinite recursion",
    0xC0000094: "integer division by zero",
    0xC000001D: "illegal instruction: often an undefined-behaviour trap fired",
    0xC0000409: "stack buffer overrun detected, or abort() was called",
    0xC0000135: "a DLL was not found: add the GCC folder to PATH or enable static linking",
    0xC0000139: "entry point not found: an incompatible DLL is on PATH (mixing MinGW versions?)",
    0x40010004: "the program was closed",
}


def describe_exit(code: int) -> str:
    if code == 0:
        return "exit code 0"
    unsigned = code & 0xFFFFFFFF
    if unsigned in _NTSTATUS:
        return f"exit code 0x{unsigned:08X}, {_NTSTATUS[unsigned]}"
    if code < 0 and not system.IS_WINDOWS:
        import signal
        try:
            return f"killed by signal {signal.Signals(-code).name}"
        except ValueError:
            return f"killed by signal {-code}"
    return f"exit code {code}"


# ------------------------------------------------------------------ peak memory
RUNNER_SOURCE = Path(__file__).resolve().with_name("runner.c")
_helper_lock = threading.Lock()
_helper_failed: set[str] = set()


def memory_helper() -> str | None:
    """Path of the devkit-run helper (devkit/runner.c), compiled once with the user's GCC
    into ~/.cdevkit/bin. None on Windows (not needed there) or if it cannot be built:
    the run then simply shows no memory figure."""
    if system.IS_WINDOWS:
        return None
    import hashlib
    try:
        source = RUNNER_SOURCE.read_bytes()
    except OSError:
        return None
    out = system.APP_DIR / "bin" / f"devkit-run-{hashlib.sha256(source).hexdigest()[:10]}"
    with _helper_lock:
        if out.is_file():
            return str(out)
        compiler = find_compiler("c")
        if not compiler or str(out) in _helper_failed:
            return None
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".tmp")
        rc, _ = system.run_capture([compiler, "-O2", "-o", str(tmp), str(RUNNER_SOURCE)],
                                   env=system.toolchain_env(), timeout=60)
        if rc != 0 or not tmp.is_file():
            _helper_failed.add(str(out))
            return None
        tmp.replace(out)
        return str(out)


# ------------------------------------------------------------------ all samples
@dataclass
class Sample:
    name: str                  # shown in the table: "sample", "2", "tests/03"
    input: Path | None         # None: the program gets an empty stdin
    expected: Path


_ANSWER_SUFFIXES = (".out", ".ans", ".a", ".answer", ".expected")


def _natural(text: str) -> list:
    """Sort key where '2' comes before '10'."""
    import re
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text)]


def _answer_for(inp: Path) -> Path | None:
    for suf in _ANSWER_SUFFIXES:
        cand = inp.with_suffix(suf)
        if cand.is_file():
            return cand
    return None


SAMPLE_FOLDERS = ("tests", "samples", "test", "sample", "data")


def find_samples(main: Path) -> list[Sample]:
    """Every (input, expected output) pair for `main`, in the layouts judges and courses use:

    * <name>.in + <name>.out (or .ans): the single sample of 1.4.0;
    * <name>.2.in, <name>-2.in, <name>_2.in + the same with .out: numbered samples;
    * a folder tests/, samples/, test/, sample/, data/ or <name>/ next to the file, holding
      any X.in with X.out (USACO's 1.in / 1.out), or <name>-X.in when several programs share it.
    An expected file without an input (<name>.out alone) runs with an empty stdin."""
    folder, stem = main.parent, main.stem
    found: dict[Path, Sample] = {}

    def add(name: str, inp: Path | None, exp: Path | None) -> None:
        if exp and exp.resolve() not in found:
            found[exp.resolve()] = Sample(name, inp, exp)

    single_in = folder / f"{stem}.in"
    add("sample", single_in if single_in.is_file() else None,
        _answer_for(single_in) if single_in.is_file() else next(
            (folder / f"{stem}{suf}" for suf in (".out", ".ans") if (folder / f"{stem}{suf}").is_file()), None))
    try:
        entries = sorted(folder.iterdir(), key=lambda p: _natural(p.name))
    except OSError:
        entries = []
    numbered = []
    for p in entries:
        middle = p.stem[len(stem):]
        if (p.suffix.lower() == ".in" and p.stem.startswith(stem) and middle[:1] in (".", "-", "_")
                and middle[1:] and p.is_file()):
            numbered.append((middle[1:], p))
    for name, p in sorted(numbered, key=lambda t: _natural(t[0])):
        add(name, p, _answer_for(p))
    # Other programs in the folder: their samples in a shared tests/ folder are not ours.
    others = {p.stem for p in entries if p.stem != stem and detect_language(p)}

    def owner(name: str) -> str | None:
        for sep in ("-", "_"):
            if sep in name:
                return name.split(sep, 1)[0]
        return None
    for sub in [*(folder / d for d in SAMPLE_FOLDERS), folder / stem]:
        if not sub.is_dir():
            continue
        ins = sorted((p for p in sub.iterdir() if p.is_file() and p.suffix.lower() == ".in"),
                     key=lambda p: _natural(p.name))
        mine = [p for p in ins if owner(p.stem) == stem]
        for p in mine or [p for p in ins if owner(p.stem) not in others]:
            add(f"{sub.name}/{p.stem}", p, _answer_for(p))
    return list(found.values())


@dataclass
class RunResult:
    rc: int | None             # None: the program could not start
    output: str
    seconds: float
    peak_bytes: int | None = None
    timed_out: bool = False


def verdict(result: RunResult, expected: str) -> tuple[str, str]:
    """('AC' | 'WA' | 'TLE' | 'RE', detail) the way an online judge says it."""
    if result.timed_out:
        return "TLE", f"still running after {result.seconds:.2f} s"
    if result.rc is None:
        return "RE", "could not start the program"
    if result.rc != 0:
        return "RE", describe_exit(result.rc)
    same, why = compare_output(result.output, expected)
    return ("AC", why) if same else ("WA", why)


VERDICT_TEXT = {"AC": "Accepted", "WA": "Wrong answer", "TLE": "Time limit exceeded", "RE": "Runtime error"}


def format_seconds(t: float) -> str:
    return f"{t * 1000:.0f} ms" if t < 1 else f"{t:.2f} s"


# ------------------------------------------------------------- compare levels
COMPARE_LEVELS = ["-O0", "-O2", "-O3"]


def compare_levels(language: str, compiler: str) -> list[str]:
    """The levels worth comparing. DMD only has "optimised or not", so -O3 would repeat -O2."""
    return COMPARE_LEVELS[:2] if is_dmd(language, compiler) else COMPARE_LEVELS


def compare_options(opts: BuildOptions, level: str) -> BuildOptions:
    """The user's options at another optimisation level. Sanitizers and the UB trap slow
    every level down by a different amount, so they are left out of the comparison."""
    return replace(opts, optimisation=level, sanitize=False, ub_trap=False, werror=False)


def compare_path(main: Path, level: str) -> Path:
    suffix = ".exe" if system.IS_WINDOWS else ""
    return main.parent / "build" / f"{main.stem}{level}{suffix}"


def compare_table(rows: list[tuple[str, list[float], int]]) -> list[str]:
    """rows: (level, run times in seconds, executable size in bytes). The first row is the
    reference: every speed-up is relative to it."""
    if not rows:
        return []
    base = statistics.median(rows[0][1]) if rows[0][1] else 0
    out = [f"{'level':<7}{'median':>11}{'fastest':>11}{'speed-up':>11}{'size':>11}"]
    for level, times, size in rows:
        if not times:
            out.append(f"{level:<7}{'failed':>11}")
            continue
        med = statistics.median(times)
        speed = f"{base / med:.1f}x" if med > 0 and base > 0 else "-"
        out.append(f"{level:<7}{format_seconds(med):>11}{format_seconds(min(times)):>11}{speed:>11}"
                   f"{system.format_bytes(size):>11}")
    return out
