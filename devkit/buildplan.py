"""One build, fixed in advance: the compiler command, the output and the options.

Shared by the launcher window and the cdk command line, so both build a file the
same way and reuse each other's executables (the rebuild check sees the same command).
Pure logic, no Qt.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from . import codetools, dlang, system, toolchain
from .languages import LANGUAGES


@dataclass
class Plan:
    """Everything one build needs, fixed when it starts: choosing another file while it
    compiles must not change where it compiles."""
    cmd: list[str]
    out: Path
    sources: list[Path]
    opts: toolchain.BuildOptions
    file: Path
    listing: bool = False       # DMD prints its assembly instead of writing a file

    @property
    def cwd(self) -> Path:
        return self.file.parent


def plan_for(file: Path, mode: str, compiler: str, sources: list[Path], opts: toolchain.BuildOptions) -> Plan:
    """The build for run mode `mode`: the normal one, the standalone one (dist/), the debug
    one, or a compile to assembly / with the vectorisation report.
    Headers kept in a folder near the file (common/, include/, ...) are found and added as -I."""
    opts = toolchain.effective_options(opts, compiler)
    if opts.language == "d":                       # the modules it imports are compiled with it
        modules, dirs = toolchain.find_d_modules(sources or [file])
        known = {Path(s).resolve() for s in sources}
        sources = [*sources, *(m for m in modules if m not in known)]
        opts = replace(opts, include_dirs=opts.include_dirs or tuple(str(d) for d in dirs))
    elif not opts.include_dirs:
        dirs = toolchain.find_include_dirs(sources or [file])
        if dirs:
            opts = replace(opts, include_dirs=tuple(str(d) for d in dirs))
    if mode in ("exe", "exe_run"):
        opts, out = toolchain.standalone_options(opts), toolchain.standalone_path(file)
    elif mode == "debug":
        opts, out = toolchain.debug_options(opts), toolchain.debug_path(file)
    elif mode == "asm":
        out = toolchain.assembly_path(file)
        return Plan(toolchain.assembly_command(compiler, file, out, opts), out, [file],
                    toolchain.assembly_options(opts), file, toolchain.is_dmd(opts.language, compiler))
    elif mode == "vec":
        cmd = toolchain.vectorise_command(compiler, file, opts)
        return Plan(cmd, toolchain.vectorise_path(file), [file], toolchain.vectorise_options(opts), file)
    else:
        out = toolchain.output_path(file)
    return Plan(toolchain.build_command(compiler, sources, out, opts), out, sources, opts, file)


def compile_plan(plan: Plan, log: system.Log, echo: bool = False) -> tuple[int, list[str]]:
    """Run the compiler: (exit code, its messages). Each message goes to `log`, in GCC's form
    whatever the compiler, so colours, underlines and hints work for D too."""
    plan.out.parent.mkdir(parents=True, exist_ok=True)
    seen: list[str] = []
    listing: list[str] = []
    skipping = 0                                   # lines left of a message that is not shown

    def each(line: str) -> None:
        nonlocal skipping
        if plan.listing and dlang.is_listing_line(line):
            listing.append(line)
            return
        if plan.opts.language == "d":
            message = dlang.gcc_style(line)
            if dlang.is_library_noise(message):
                skipping = 2                       # the code and the ^ under it follow
                return
            if skipping and message == line:
                skipping -= 1
                return
            skipping, line = 0, message
        seen.append(line)
        log(line)
    if echo:
        log("$ " + system.format_cmd(plan.cmd))
    rc = system.run_stream(plan.cmd, each, env=system.toolchain_env(), cwd=plan.cwd, echo=False)
    if rc == 0 and plan.listing:
        plan.out.write_text("\n".join(listing) + "\n", encoding="utf-8")
    return rc, seen


def read_assembly(plan: Plan) -> list[str]:
    """The assembly a plan for mode "asm" made, cleaned for reading, with readable names."""
    text = plan.out.read_text(encoding="utf-8", errors="replace")
    if plan.listing:
        lines = dlang.clean_listing(text, dlang.module_name(plan.file))
    else:
        lines = codetools.clean_assembly(text, plan.file)
    joined = "\n".join(lines)
    if plan.opts.language == "d":                  # _D1a3sumFAiZi  ->  a.sum(int[])
        joined = dlang.demangle(joined)
    elif plan.opts.language == "cpp":              # _Z3sumPKfi  ->  sum(float const*, int)
        filt = system.find_tool("c++filt")
        rc, out = (system.run_capture([filt], env=system.toolchain_env(), cwd=plan.cwd, timeout=30,
                                      input_text=joined) if filt else (1, ""))
        joined = out if rc == 0 and out.strip() else joined
    return joined.splitlines()


def record_build(plan: Plan, compiler_version: str | None) -> None:
    """Remember the command and the included headers, for the next rebuild check."""
    if plan.opts.language == "d":                  # no headers: every module is in plan.sources
        toolchain.write_stamp(plan.out, plan.cmd, compiler_version, [])
        return
    rc, text = system.run_capture(toolchain.dependency_command(plan.cmd[0], plan.sources, plan.opts),
                                  env=system.toolchain_env(), cwd=plan.cwd, timeout=60)
    deps = []
    if rc == 0:
        for dep in toolchain.parse_depfile(text):
            p = Path(dep)
            deps.append(str(p if p.is_absolute() else (plan.cwd / p).resolve()))
    toolchain.write_stamp(plan.out, plan.cmd, compiler_version, deps)


# The launcher's switches, with the defaults its window uses.
SWITCH_DEFAULTS = {"warnings": True, "werror": False, "debug": True, "sanitize": False, "ub_trap": False,
                   "gnu": False, "hints": True, "whole_folder": False, "static": False}


def options_from_settings(settings: dict, language: str, gcc_major: int = 0) -> toolchain.BuildOptions:
    """The build options the launcher window would use for `language`, read from its saved
    settings (~/.cdevkit/launcher.json), so the command line builds what F5 builds."""
    def on(key: str) -> bool:
        return bool(settings.get(key, SWITCH_DEFAULTS[key]))
    standards = dict(toolchain.DEFAULT_STANDARD, **(settings.get("standards") or {}))
    standard = standards.get(language, toolchain.DEFAULT_STANDARD[language])
    allowed = toolchain.supported_standards(language, gcc_major)
    if standard not in allowed:
        standard = toolchain.DEFAULT_STANDARD[language]
    opt = settings.get("optimisation", "-O0")
    return toolchain.BuildOptions(
        language=language, standard=standard,
        optimisation=opt if opt in toolchain.OPTIMISATIONS else "-O0",
        warnings=on("warnings"), debug=on("debug"), werror=on("werror"), ub_trap=on("ub_trap"),
        static=on("static") and not system.IS_MAC, gnu=on("gnu"),
        sanitize=on("sanitize") and toolchain.sanitizers_supported(),
        extra_flags=str(settings.get(LANGUAGES[language].flags_setting, "") or ""), gcc_major=gcc_major,
    )
