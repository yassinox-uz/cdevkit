"""cdk: the C/C++ DevKit from a terminal. Builds and runs like the launcher, without a window.

    cdk                      run the file last run here (or pick one)
    cdk bv                   run the file whose name best matches "bv" (bfs_v2.cpp)
    cdk run main.cpp -- 5 7  run with arguments (everything after -- goes to the program)
    cdk test                 judge every sample: Accepted, Wrong answer, TLE, Runtime error
    cdk watch -T             re-test on every save

Messages from cdk go to stderr, so stdout carries only what the program prints:
`cdk run main.cpp > out.txt` captures the program alone. Settings (standard,
optimisation, switches) come from the launcher window, and the options here override them.
Pure Python, no Qt: it also works over SSH and on machines without a display.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

from . import __version__, codetools, fuzzy, hints, pick, system, templates, toolchain
from .buildplan import Plan, options_from_settings, plan_for, record_build

PROG = "cdk"


# ------------------------------------------------------------------ output
class Style:
    """ANSI colours, on only for a terminal and when NO_COLOR is not set."""
    on = False
    RED, GREEN, YELLOW, DIM, BOLD, RESET = "\033[31m", "\033[32m", "\033[33m", "\033[2m", "\033[1m", "\033[0m"

    @classmethod
    def setup(cls, force: bool | None = None) -> None:
        for stream in (sys.stdout, sys.stderr):
            try:                                      # a redirected Windows console is cp1252: ✓ must not crash
                stream.reconfigure(errors="replace")
            except (AttributeError, ValueError):
                pass
        if force is not None:
            cls.on = force
            return
        cls.on = sys.stderr.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb"
        if cls.on and system.IS_WINDOWS:
            cls.on = _enable_windows_vt()

    @classmethod
    def paint(cls, text: str, *codes: str) -> str:
        return "".join(codes) + text + cls.RESET if cls.on and codes else text


def _enable_windows_vt() -> bool:
    """Switch the Windows console to understand ANSI colours (Windows 10 and later)."""
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-12)            # STD_ERROR_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))   # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:  # noqa: BLE001  (no colours is fine)
        return False


def say(text: str = "", *codes: str) -> None:
    print(Style.paint(text, *codes), file=sys.stderr, flush=True)


def ok(text: str) -> None:
    say("✓ " + text, Style.GREEN)


def err(text: str) -> None:
    say("error: " + text, Style.RED)


def note(text: str) -> None:
    say(text, Style.DIM)


def gcc_line(line: str) -> None:
    low = line.lower()
    if " error:" in low or low.startswith("error") or "fatal error" in low or "undefined reference" in low:
        say(line, Style.RED)
    elif " warning:" in low:
        say(line, Style.YELLOW)
    elif " note:" in low:
        say(line, Style.DIM)
    else:
        say(line)


RULE = "─" * 30


class CliError(Exception):
    """Stops the command with a message and an exit code (2: you asked for something impossible)."""

    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


# ------------------------------------------------------------------ options
def parse_standard(text: str, language: str) -> tuple[str, bool]:
    """(standard, gnu) from what was typed: 17, c++17, gnu++17, c11, 2b... for `language`."""
    t = text.strip().lower()
    gnu = t.startswith("gnu")
    if gnu:
        t = t[3:]
        t = t[2:] if t.startswith("++") else t       # gnu++17 -> 17, gnu17 -> 17
    for prefix in ("c++", "cpp", "c"):
        if t.startswith(prefix):
            t = t[len(prefix):]
            break
    std = ("c++" if language == "cpp" else "c") + t
    if std not in toolchain.STANDARDS[language]:              # a draft name: c++2a -> c++20
        std = {d: s for s, _, d in toolchain._DRAFT_NAMES}.get(std, std)
    if std not in toolchain.STANDARDS[language]:
        known = ", ".join(s.replace("c++", "").replace("c", "") for s in toolchain.STANDARDS[language])
        raise CliError(f"unknown {'C++' if language == 'cpp' else 'C'} standard '{text}'. Try one of: {known}")
    return std, gnu


class Context:
    """The file, the compiler and the options of one command, from settings plus flags."""

    def __init__(self, args: argparse.Namespace, file: Path):
        self.args = args
        self.file = file
        lang = toolchain.detect_language(file)
        if lang is None:
            raise CliError(f"{file.name} is not a .c or .cpp file.")
        self.lang = lang
        compiler = toolchain.find_compiler(lang)
        if not compiler:
            raise CliError(f"{toolchain.compiler_name(lang)} not found. Install the Classic pack with the setup "
                           f"app, then check with:  {PROG} doctor", 1)
        info = toolchain.compiler_info(lang)
        if info.is_clang:
            note(f"note: {compiler} is Apple Clang, not GCC. Install GCC from the setup app's Classic pack.")
        self.compiler = compiler
        self.version = None if info.is_clang else info.version
        self.major = toolchain.gcc_major(self.version)
        self.settings = system.Settings("launcher").data
        opts = options_from_settings(self.settings, lang, self.major)
        if getattr(args, "std", None):
            std, gnu = parse_standard(args.std, lang)
            opts.standard, opts.gnu = std, gnu or opts.gnu
        if getattr(args, "opt", None):
            level = "-O" + args.opt.lstrip("-").lstrip("O")
            if level not in toolchain.OPTIMISATIONS:
                raise CliError(f"unknown optimisation level {args.opt}. Use one of: 0, g, 2, 3 (as in -O2).")
            opts.optimisation = level
        if getattr(args, "san", None) is not None:
            if args.san and not toolchain.sanitizers_supported():
                note("note: memory checks need AddressSanitizer, which MinGW GCC on Windows does not have.")
            opts.sanitize = bool(args.san) and toolchain.sanitizers_supported()
        if getattr(args, "flags", None) is not None:
            opts.extra_flags = args.flags
        self.opts = opts
        self.whole = bool(getattr(args, "whole", False) or self.settings.get("whole_folder", False))
        self.hints = bool(self.settings.get("hints", True))

    def sources(self) -> list[Path]:
        return toolchain.collect_sources(self.file, self.whole)

    def plan(self, mode: str = "here") -> Plan:
        return plan_for(self.file, mode, self.compiler, self.sources(), self.opts)

    def env(self, plan: Plan | None = None) -> dict:
        return toolchain.sanitizer_env() if plan and plan.opts.sanitize else system.toolchain_env()


# ------------------------------------------------------------------ building
def compile_plan(ctx: Context, plan: Plan, quiet: bool = False) -> bool:
    """Run GCC for `plan`, its messages coloured, with plain-English hints when it fails."""
    plan.out.parent.mkdir(parents=True, exist_ok=True)
    if getattr(ctx.args, "verbose", False):
        note("$ " + system.format_cmd(plan.cmd))
    elif not quiet:
        extra = ""
        if plan.opts.include_dirs:
            extra = ", headers from " + ", ".join(_rel(Path(d), plan.cwd) for d in plan.opts.include_dirs)
        note(f"Building {plan.file.name}  ({plan.opts.standard}, {plan.opts.optimisation}{extra})")
    seen: list[str] = []

    def log(line: str) -> None:
        seen.append(line)
        gcc_line(line)
    start = time.perf_counter()
    rc = system.run_stream(plan.cmd, log, env=system.toolchain_env(), cwd=plan.cwd, echo=False)
    took = time.perf_counter() - start
    if rc == 0:
        record_build(plan, ctx.version)
        if not quiet:
            ok(f"Built {plan.out.name} in {took:.2f} s")
        return True
    err(f"build failed (exit {rc}).")
    if ctx.hints:
        for h in hints.hints_for(seen):
            say("hint: " + h, Style.YELLOW)
    return False


def ensure_built(ctx: Context, plan: Plan, quiet: bool = False) -> bool:
    """Build only when something changed (the launcher's rebuild check), or always with --rebuild."""
    if not getattr(ctx.args, "rebuild", False):
        rebuild, reason = toolchain.needs_build(plan.out, plan.cmd, ctx.version, plan.sources)
        if not rebuild:
            return True
        if plan.out.exists() and not quiet:
            note(f"Rebuilding: {reason}.")
    return compile_plan(ctx, plan, quiet)


# ------------------------------------------------------------------ running
def shell_code(rc: int) -> int:
    """A program's status as cdk's own exit code: a signal N becomes 128+N (as shells do),
    and a big Windows crash code keeps its 32 bits."""
    if rc < 0 and not system.IS_WINDOWS:
        return 128 - rc
    rc &= 0xFFFFFFFF
    return rc - (1 << 32) if rc > 0x7FFFFFFF else rc


def footer(rc: int | None, took: float, peak: int | None, ctx: Context, stopped: bool = False,
           limit: float = 0) -> None:
    mem = f"  ·  peak memory {system.format_bytes(peak)}" if peak else ""
    say(RULE, Style.DIM)
    if stopped:
        err(f"time limit exceeded: stopped after {limit:g} s")
        if ctx.hints:
            say("hint: " + hints.TIME_LIMIT_HINT, Style.YELLOW)
        return
    if rc is None:
        say(f"Stopped (Ctrl+C) after {toolchain.format_seconds(took)}", Style.YELLOW)
        return
    desc = toolchain.describe_exit(rc)
    if rc == 0:
        ok(f"Finished in {toolchain.format_seconds(took)}, {desc}{mem}")
        return
    err(f"{desc} (after {toolchain.format_seconds(took)}){mem}")
    crash = hints.crash_hint(desc) if rc != 1 and ctx.hints else None
    if crash:
        say("hint: " + crash, Style.YELLOW)


def run_interactive(ctx: Context, exe: Path, args: list[str], stdin_file: Path | None,
                    limit: float = 0, quiet: bool = False, cwd: Path | None = None) -> int:
    """Run in this terminal: the program reads the keyboard (or `stdin_file`) and prints here.
    Ctrl+C stops the program, not cdk, which then reports it. Returns cdk's exit code."""
    cmd = [str(exe), *args]
    stats = None
    helper = toolchain.memory_helper() if not limit else None   # a time limit must kill the program itself
    if helper:
        stats = exe.parent / f".{exe.name}.{os.getpid()}.mem"
        cmd = [helper, str(stats), *cmd]
    stdin = open(stdin_file, "rb") if stdin_file else None
    old = signal.getsignal(signal.SIGINT)
    interrupted = False
    try:
        start = time.perf_counter()
        try:
            proc = subprocess.Popen(cmd, cwd=cwd or ctx.file.parent, env=ctx.env(), stdin=stdin)
        except OSError as exc:
            raise CliError(f"could not start {exe.name}: {exc}", 1) from None
        # Only now: an ignored signal is inherited, and the program must still stop on Ctrl+C.
        # Ctrl+C reaches the program (same terminal); cdk ignores it and waits to report.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        timer = None
        fired = threading.Event()
        if limit > 0:
            def expire():
                if proc.poll() is None:
                    fired.set()
                    proc.kill()
            timer = threading.Timer(limit, expire)
            timer.daemon = True
            timer.start()
        rc, peak = system.wait_with_usage(proc, stats)
        took = time.perf_counter() - start
        if timer:
            timer.cancel()
        interrupted = rc in (-signal.SIGINT, 0xC000013A, 3221225786)
    finally:
        signal.signal(signal.SIGINT, old)
        if stdin:
            stdin.close()
        if stats:
            try:
                stats.unlink()
            except OSError:
                pass
    if fired.is_set():
        footer(None, took, None, ctx, stopped=True, limit=limit)
        return system.EXIT_TIMEOUT
    if interrupted:
        footer(None, took, peak, ctx)
        return system.EXIT_CANCELLED
    if not (quiet and rc == 0):
        footer(rc, took, peak, ctx)
    return shell_code(rc)


def run_quiet(ctx: Context, exe: Path, args: list[str], data: bytes, limit: float,
              env: dict | None = None, cwd: Path | None = None) -> toolchain.RunResult:
    """Run with `data` on stdin and the output kept, not shown: for tests and timings.
    The program gets its own process group, so a time limit stops it and its children."""
    cmd = [str(exe), *args]
    stats = None
    helper = toolchain.memory_helper()
    if helper:
        stats = exe.parent / f".{exe.name}.{os.getpid()}-{threading.get_ident()}.mem"
        cmd = [helper, str(stats), *cmd]
    try:
        proc = subprocess.Popen(cmd, cwd=cwd or ctx.file.parent, env=env or system.toolchain_env(),
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                **({"creationflags": system.CREATE_NO_WINDOW} if system.IS_WINDOWS
                                   else {"start_new_session": True}))
    except OSError as exc:
        return toolchain.RunResult(None, str(exc), 0.0)
    fired = threading.Event()

    def expire():
        if proc.poll() is None:
            fired.set()
            system.kill_tree(proc)
    timer = threading.Timer(limit, expire) if limit > 0 else None
    if timer:
        timer.daemon = True
        timer.start()

    def feed():
        try:
            if data:
                proc.stdin.write(data)
            proc.stdin.close()
        except OSError:
            pass
    threading.Thread(target=feed, daemon=True).start()
    start = time.perf_counter()
    chunks: list[bytes] = []
    size = 0
    try:
        while True:
            chunk = proc.stdout.read1(65536)
            if not chunk:
                break
            if size < 20_000_000:                      # a runaway printer must not eat the memory
                chunks.append(chunk)
                size += len(chunk)
        rc, peak = system.wait_with_usage(proc, stats)
    except KeyboardInterrupt:
        system.kill_tree(proc)
        raise
    finally:
        if timer:
            timer.cancel()
        proc.stdout.close()
    took = time.perf_counter() - start
    text = b"".join(chunks).decode("utf-8", errors="replace")
    return toolchain.RunResult(None if fired.is_set() else rc, text, took, peak, fired.is_set())


def input_bytes(path: Path | None) -> bytes:
    if not path:
        return b""
    try:
        return toolchain.clean_input_bytes(path.read_bytes())
    except OSError as exc:
        raise CliError(f"cannot read {path}: {exc}") from None


def pasted_input(ctx: Context) -> Path:
    """--paste: the clipboard (a sample copied from the problem's page), cleaned like the
    launcher's Input box, in build/<name>.paste.in, to send to the program."""
    text = system.read_clipboard()
    if text is None:
        raise CliError("cannot read the clipboard" + (": install wl-clipboard, xclip or xsel" if system.IS_LINUX else ""))
    text = toolchain.clean_input(text)
    if not text:
        raise CliError("the clipboard is empty: copy the sample input first")
    path = ctx.file.parent / "build" / f"{ctx.file.stem}.paste.in"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    lines = text.count("\n")
    note(f"Input from the clipboard: {lines} line{'s' * (lines != 1)}, {len(text.split())} values")
    return path


def chosen_input(ctx: Context, args: argparse.Namespace) -> Path | None:
    """The file to send to the program: -i FILE, or --paste (the clipboard), or None."""
    if getattr(args, "paste", False):
        if getattr(args, "input", None):
            raise CliError("use -i FILE or --paste, not both")
        return pasted_input(ctx)
    if getattr(args, "input", None):
        path = Path(args.input)
        if not path.is_file():
            raise CliError(f"no input file {path}")
        return path
    return None


def io_folder(ctx: Context, plan: Plan, stdin: Path | None) -> tuple[toolchain.FileIO, Path]:
    """For a program that reads and writes files (USACO's freopen("paint.in", ...)): its input
    file written into build/files/<name>/, the folder it runs in. Otherwise the source's folder."""
    io = toolchain.file_io_for(ctx.file, plan.opts.extra_flags)
    if not io:
        return io, plan.cwd
    folder, msg = toolchain.stage_input(io, ctx.file, input_bytes(stdin) if stdin else None)
    if folder is None:
        raise CliError(msg + " Or give it with -i FILE or --paste.")
    if folder != plan.cwd:
        note(f"note: {ctx.file.name} reads {io.input or 'stdin'} and writes {io.output or 'stdout'}; "
             f"it runs in {_rel(folder, plan.cwd)}.")
    if msg:
        note(msg.replace("Input box", stdin.name if stdin else "Input box"))
    return io, folder


def show_output_file(io: toolchain.FileIO, folder: Path) -> None:
    """What the program wrote to its output file, on stdout as if it had printed it."""
    if not io.output:
        return
    text = toolchain.read_output_file(io, folder)
    if text is None:
        note(f"note: the program did not write {io.output}.")
        return
    say(f"── {io.output} " + "─" * max(4, 28 - len(io.output)), Style.DIM)
    sys.stdout.write(text if not text or text.endswith("\n") else text + "\n")
    sys.stdout.flush()


def time_limit(args: argparse.Namespace, ctx: Context, default: float = 0) -> float:
    value = getattr(args, "time_limit", None)
    if value is None:
        value = float(ctx.settings.get("time_limit", 0) or 0) or default
    return max(0.0, float(value))


# ------------------------------------------------------------------ choosing the file
def find_file(args: argparse.Namespace) -> Path:
    root = Path.cwd()
    try:
        file = pick.resolve(getattr(args, "file", None), root)
    except pick.PickError as exc:
        raise CliError(str(exc)) from None
    try:
        if file.is_relative_to(root.resolve()):
            pick.remember(root.resolve(), file)
    except (OSError, ValueError):
        pass
    return file


def context(args: argparse.Namespace) -> Context:
    return Context(args, find_file(args))


# ------------------------------------------------------------------ commands
def cmd_run(args: argparse.Namespace) -> int:
    ctx = context(args)
    plan = ctx.plan()
    if not ensure_built(ctx, plan, quiet=args.quiet):
        return 1
    stdin = chosen_input(ctx, args)
    io, folder = io_folder(ctx, plan, stdin)
    if not args.quiet:
        shown = system.format_cmd([plan.out.name, *args.program_args])
        note(f"$ {shown}" + (f" < {_rel(stdin, Path.cwd())}" if stdin and not io.input else ""))
        say(RULE, Style.DIM)
    code = run_interactive(ctx, plan.out, args.program_args, stdin, time_limit(args, ctx), args.quiet, folder)
    show_output_file(io, folder)
    return code


def _rel(path: Path, folder: Path) -> str:
    try:
        return os.path.relpath(path, folder).replace(os.sep, "/")
    except ValueError:                        # another drive on Windows
        return str(path)


CMD_MODES = {"run": "here", "exe": "exe", "debug": "debug", "asm": "asm", "vec": "vec"}


def cmd_cmd(args: argparse.Namespace) -> int:
    """The GCC command cdk (and F5 in the launcher) would run, on stdout, ready to paste."""
    ctx = context(args)
    plan = ctx.plan(CMD_MODES[args.mode])
    print(system.format_cmd(plan.cmd))
    if plan.opts.include_dirs:
        note("-I added for headers found in: " + ", ".join(_rel(Path(d), plan.cwd) for d in plan.opts.include_dirs))
    note(f"(run it from {plan.cwd})")
    return 0


def cmd_completion(args: argparse.Namespace) -> int:
    """The script on stdout, so  eval "$(cdk completion bash)"  loads it; the hint on stderr."""
    from . import cli_completion
    sys.stdout.write(cli_completion.script(args.shell, dict(HELP)))
    if sys.stdout.isatty():
        note("Load it from your shell's start-up file:  " + cli_completion.LOAD_HINT[args.shell])
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    ctx = context(args)
    return 0 if compile_plan(ctx, ctx.plan()) else 1


def cmd_exe(args: argparse.Namespace) -> int:
    ctx = context(args)
    plan = ctx.plan("exe")
    if not compile_plan(ctx, plan):
        return 1
    size = plan.out.stat().st_size / 1024 if plan.out.exists() else 0
    ok(f"Standalone executable: {plan.out}  ({size:,.0f} KB)")
    if system.IS_MAC:
        note("note: macOS does not allow fully static programs; the GCC runtime is linked in.")
    else:
        note("It is statically linked: it runs on another computer with the same system, without GCC.")
    return 0


TEST_LIMIT_DEFAULT = 10.0


def judge(ctx: Context, plan: Plan, args: argparse.Namespace) -> tuple[int, int]:
    """Every sample with a verdict, as a table. Returns (passed, total)."""
    samples = toolchain.find_samples(ctx.file)
    stem = ctx.file.stem
    if not samples:
        raise CliError(f"no samples found for {ctx.file.name}. Put them next to it as {stem}.in + {stem}.out, "
                       f"{stem}.2.in + {stem}.2.out..., or in a tests/ folder as 1.in + 1.out...", 1)
    limit = time_limit(args, ctx, TEST_LIMIT_DEFAULT)
    io = toolchain.file_io_for(ctx.file, plan.opts.extra_flags)
    if io:
        note(f"note: {ctx.file.name} reads {io.input or 'stdin'} and writes {io.output or 'stdout'}: each sample "
             f"is written to {io.input or 'stdin'} in {_rel(toolchain.io_folder(ctx.file), plan.cwd)}.")
    n = len(samples)
    note(f"$ {system.format_cmd([plan.out.name, *args.program_args])}   on {n} sample{'s' * (n != 1)}, "
         f"time limit {limit:g} s")
    say(RULE, Style.DIM)
    say(f"   #  {'test':<16}{'verdict':<22}{'time':>8}{'memory':>11}", Style.BOLD)
    passed = 0
    slowest = 0.0
    env = ctx.env(plan)
    for i, smp in enumerate(samples, start=1):
        try:
            data = toolchain.clean_input_bytes(smp.input.read_bytes()) if smp.input else b""
            expected = smp.expected.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            err(f"{smp.name}: cannot read the sample: {exc}")
            continue
        folder = plan.cwd
        if io:
            folder = toolchain.stage_input(io, ctx.file, data)[0] or toolchain.io_folder(ctx.file)
        res = run_quiet(ctx, plan.out, args.program_args, data, limit, env, folder)
        written = toolchain.read_output_file(io, folder)
        if written is not None:
            res = replace(res, output=written)
        code, why = toolchain.verdict(res, expected)
        passed += code == "AC"
        slowest = max(slowest, res.seconds)
        mem = system.format_bytes(res.peak_bytes) if res.peak_bytes else ""
        line = (f"{'✓' if code == 'AC' else '✗'} {i:>2}  {smp.name:<16}{toolchain.VERDICT_TEXT[code]:<22}"
                f"{toolchain.format_seconds(res.seconds):>8}{mem:>11}")
        say(line, Style.GREEN if code == "AC" else Style.RED)
        if code != "AC":
            say(f"        {why}")
            if code == "WA":
                for diff in toolchain.output_diff(res.output, expected, 3):
                    say(f"      {diff}", Style.DIM)
            if code == "RE":
                for out_line in res.output.rstrip().splitlines()[-3:]:
                    say(f"        │ {out_line[:200]}", Style.DIM)
            if ctx.hints:
                extra = ([hints.TIME_LIMIT_HINT] if code == "TLE" else
                         hints.sanitizer_hints(res.output.splitlines(), 1) or
                         ([hints.crash_hint(why)] if code == "RE" and hints.crash_hint(why) else []))
                for h in extra:
                    say(f"        hint: {h}", Style.YELLOW)
    say(RULE, Style.DIM)
    if passed == n:
        ok(f"All {n} tests passed  ·  slowest {toolchain.format_seconds(slowest)}")
    else:
        err(f"{passed} of {n} tests passed")
    return passed, n


def cmd_test(args: argparse.Namespace) -> int:
    ctx = context(args)
    plan = ctx.plan()
    if not ensure_built(ctx, plan):
        return 1
    passed, n = judge(ctx, plan, args)
    return 0 if passed == n else 1


def cmd_bench(args: argparse.Namespace) -> int:
    ctx = context(args)
    plan = ctx.plan()
    if plan.opts.optimisation == "-O0":
        note("note: built with -O0, so times are slower than they could be. Add -O2 to measure real speed.")
    if not ensure_built(ctx, plan):
        return 1
    runs = args.runs or int(ctx.settings.get("bench_runs", 10) or 10)
    stdin = chosen_input(ctx, args)
    data = input_bytes(stdin)
    _, folder = io_folder(ctx, plan, stdin)
    note(f"$ {system.format_cmd([plan.out.name, *args.program_args])}   × {runs}, output hidden")
    times: list[float] = []
    for i in range(1, runs + 1):
        res = run_quiet(ctx, plan.out, args.program_args, data, 0, cwd=folder)
        if res.rc != 0:
            err(f"run {i} failed, {toolchain.describe_exit(res.rc) if res.rc is not None else 'did not start'}")
            return 1
        times.append(res.seconds)
        say(f"  run {i:>3}: {res.seconds * 1000:9.2f} ms", Style.DIM)
    ok(f"{len(times)} runs: {toolchain.timing_summary(times)}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    ctx = context(args)
    plan = ctx.plan()
    runs = args.runs or int(ctx.settings.get("bench_runs", 10) or 10)
    stdin = chosen_input(ctx, args)
    data = input_bytes(stdin)
    _, folder = io_folder(ctx, plan, stdin)
    rows: list[tuple[str, list[float], int]] = []
    for level in toolchain.COMPARE_LEVELS:
        opts = toolchain.compare_options(plan.opts, level)
        out = toolchain.compare_path(plan.file, level)
        sub = Plan(toolchain.build_command(plan.cmd[0], plan.sources, out, opts), out, plan.sources, opts, plan.file)
        say(f"── {level} ──────────────────────────", Style.BOLD)
        if not ensure_built(ctx, sub, quiet=True):
            rows.append((level, [], 0))
            if level == toolchain.COMPARE_LEVELS[0]:
                return 1                                  # it does not compile: the errors are above
            continue
        times: list[float] = []
        for _ in range(runs):
            res = run_quiet(ctx, out, args.program_args, data, 0, cwd=folder)
            if res.rc != 0:
                err(f"{level}: {toolchain.describe_exit(res.rc) if res.rc is not None else 'did not start'}")
                times = []
                break
            times.append(res.seconds)
        if times:
            note(f"{len(times)} runs, median {toolchain.format_seconds(statistics.median(times))}")
        rows.append((level, times, out.stat().st_size if out.exists() else 0))
    say(RULE, Style.DIM)
    for line in toolchain.compare_table(rows):
        say(line)
    timed = [(lv, t) for lv, t, _ in rows if t]
    if len(timed) >= 2 and rows[0][1]:
        best = min(timed, key=lambda r: statistics.median(r[1]))
        gain = statistics.median(rows[0][1]) / max(statistics.median(best[1]), 1e-9)
        ok(f"Fastest: {best[0]}, {gain:.1f}x the speed of {rows[0][0]}")
        if max(statistics.median(t) for _, t in timed) < 0.005:
            note("note: every run takes under 5 ms, mostly starting the program. Give it a bigger input "
                 "(-i FILE) to see what the optimiser changes.")
        return 0
    return 1


def cmd_asm(args: argparse.Namespace) -> int:
    ctx = context(args)
    plan = ctx.plan("asm")
    if not compile_plan(ctx, plan, quiet=True):
        return 1
    try:
        text = plan.out.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise CliError(f"cannot read {plan.out.name}: {exc}", 1) from None
    filt = system.find_tool("c++filt")
    if filt and plan.opts.language == "cpp":
        rc, demangled = system.run_capture([filt], env=system.toolchain_env(), cwd=plan.cwd, timeout=30,
                                           input_text=text)
        if rc == 0 and demangled.strip():
            text = demangled
    lines = codetools.clean_assembly(text, plan.file)
    for ln in lines:                                   # stdout: `cdk asm x.cpp | less` works
        print(ln)
    sys.stdout.flush()
    count = sum(1 for ln in lines if ln.startswith("        "))
    ok(f"{count} instructions at {plan.opts.optimisation}. Full file: {plan.out}")
    if plan.opts.optimisation == "-O0":
        note("note: -O0 keeps every variable in memory. Add -O2 to see the code a real build runs.")
    return 0


def cmd_vec(args: argparse.Namespace) -> int:
    ctx = context(args)
    plan = ctx.plan("vec")
    if plan.opts.optimisation != ctx.opts.optimisation:
        note(f"note: using {plan.opts.optimisation}: GCC vectorises loops from -O3 (and only a few at -O2).")
    seen: list[str] = []
    plan.out.parent.mkdir(parents=True, exist_ok=True)
    rc = system.run_stream(plan.cmd, seen.append, env=system.toolchain_env(), cwd=plan.cwd, echo=False)
    if rc != 0:
        for ln in seen:
            gcc_line(ln)
        err("the file does not compile; fix it first.")
        return 1
    try:
        plan.out.unlink()
    except OSError:
        pass
    loops = codetools.vectorisation_report(seen, plan.file, plan.cwd)
    if not loops:
        say("No loop in this file reached the vectoriser (loops with a fixed, tiny count are often unrolled).")
        return 0
    for rep in loops:
        what = (f"vectorised, {rep.detail}" if rep.vectorised
                else f"not vectorised: {codetools.explain_reason(rep.detail)}")
        say(f"{plan.file.name}:{rep.line}: {'✓' if rep.vectorised else '✗'} {what}",
            Style.GREEN if rep.vectorised else Style.YELLOW)
        say(f"    {rep.code}", Style.DIM)
    ok(f"{sum(r.vectorised for r in loops)} of {len(loops)} loops vectorised.")
    return 0


def cmd_debug(args: argparse.Namespace) -> int:
    ctx = context(args)
    debugger = toolchain.find_debugger()
    if not debugger:
        raise CliError("no debugger found. Install GDB from the Classic pack"
                       + (" (or the Xcode tools for LLDB)." if system.IS_MAC else "."), 1)
    plan = ctx.plan("debug")
    if not ensure_built(ctx, plan):
        return 1
    note(f"Starting {Path(debugger).name}. Try: break main, run, next, print <variable>, continue, quit.")
    proc = subprocess.Popen(toolchain.debugger_command(debugger, plan.out, args.program_args),
                            cwd=plan.cwd, env=system.toolchain_env())
    old = signal.signal(signal.SIGINT, signal.SIG_IGN)   # after the start: Ctrl+C belongs to the debugger
    try:
        return proc.wait()
    finally:
        signal.signal(signal.SIGINT, old)


def cmd_list(args: argparse.Namespace) -> int:
    root = Path(args.folder or ".").resolve()
    files = pick.runnable_files(root)
    if not files:
        say(f"No C or C++ file with a main() in {root}.")
        return 1
    last = pick.last_file(root)
    for p in files:
        rel = fuzzy.relative(str(p), str(root))
        print(rel + ("   ← last run" if p == last and sys.stdout.isatty() else ""))
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    if args.list or not args.name:
        say("Templates (cdk new NAME -t KEY):", Style.BOLD)
        for t in templates.TEMPLATES:
            say(f"  {t.key:<14}{t.title}: {t.description}")
        return 0 if args.list else 2
    key = args.template
    if not key:
        lang = "c" if args.name.lower().endswith(".c") else "cpp"
        key = "c_hello" if lang == "c" else "cpp_hello"
    if key not in templates.BY_KEY:
        raise CliError(f"no template '{key}'. See:  {PROG} new --list")
    try:
        files = templates.create(Path.cwd(), args.name, key, overwrite=args.force)
    except FileExistsError as exc:
        raise CliError(f"{Path(str(exc)).name} already exists. Add --force to replace it.") from None
    for f in files:
        ok(f"Created {f.name}")
    pick.remember(Path.cwd().resolve(), files[0])
    note(f"Run it with:  {PROG} run {files[0].name}")
    return 0


# ------------------------------------------------------------------ watch
def _watched(plan: Plan) -> dict[Path, float]:
    """The sources and every header the last build used, with their modification times."""
    paths = {*plan.sources}
    try:
        import json
        stamp = json.loads(toolchain.stamp_path(plan.out).read_text(encoding="utf-8"))
        paths |= {Path(d) for d in stamp.get("deps", [])}
    except (OSError, ValueError):
        pass
    out = {}
    for p in paths:
        try:
            out[p] = p.stat().st_mtime
        except OSError:
            out[p] = 0.0
    return out


def cmd_watch(args: argparse.Namespace) -> int:
    ctx = context(args)
    plan = ctx.plan()
    sample_in, _ = toolchain.sample_files(ctx.file)
    stdin_path = chosen_input(ctx, args) or sample_in
    clear = not args.no_clear and sys.stderr.isatty()
    say(f"Watching {ctx.file.name}: {'testing' if args.test else 'running'} on every save. Ctrl+C to stop.",
        Style.BOLD)
    proc = None
    try:
        while True:
            if clear:
                print("\033[2J\033[H" if Style.on or not system.IS_WINDOWS else "", end="", file=sys.stderr)
            say(f"── {time.strftime('%H:%M:%S')}  {ctx.file.name} ──", Style.DIM)
            if ensure_built(ctx, plan, quiet=False):
                if args.test:
                    try:
                        judge(ctx, plan, args)
                    except CliError as exc:
                        err(str(exc))
                else:
                    try:
                        io, folder = io_folder(ctx, plan, stdin_path)
                    except CliError as exc:
                        err(str(exc))
                        io, folder = toolchain.FileIO(), None
                    if folder and stdin_path and not io.input:
                        note(f"Input from {stdin_path.name}")
                    stdin = (open(stdin_path, "rb") if folder and stdin_path and stdin_path.is_file()
                             else subprocess.DEVNULL)
                    start = time.perf_counter()
                    if folder:                        # None: it reads a file nobody gave it (said above)
                        proc = subprocess.Popen([str(plan.out), *args.program_args], cwd=folder, env=ctx.env(plan),
                                                stdin=stdin,
                                                **({} if system.IS_WINDOWS else {"start_new_session": True}))
                    if stdin is not subprocess.DEVNULL:
                        stdin.close()
            seen = _watched(plan)
            while True:
                if proc and proc.poll() is not None:
                    footer(proc.returncode, time.perf_counter() - start, None, ctx)
                    proc = None
                    if not args.test and folder:
                        show_output_file(io, folder)
                time.sleep(0.25)
                now = _watched(plan)
                if now != seen:
                    if proc:
                        system.kill_tree(proc)
                        note("(stopped the old run)")
                    time.sleep(0.15)                  # editors save in several steps
                    break
    except KeyboardInterrupt:
        if proc and proc.poll() is None:
            system.kill_tree(proc)
        say()
        return 0


# ------------------------------------------------------------------ doctor
def cmd_doctor(args: argparse.Namespace) -> int:
    problems = 0

    def row(label: str, value: str, state: str = "ok") -> None:
        mark, colour = {"ok": ("✓", Style.GREEN), "warn": ("!", Style.YELLOW), "bad": ("✗", Style.RED)}[state]
        say(f"{Style.paint(mark, colour)} {label:<14}{value}")

    say(f"cdk {__version__}  ·  {system.PLATFORM_NAME}  ·  Python {sys.version.split()[0]}", Style.BOLD)
    for lang in ("c", "cpp"):
        info = toolchain.compiler_info(lang)
        name = toolchain.compiler_name(lang)
        if not info.path:
            row(name, "not found: install the Classic pack in the setup app", "bad")
            problems += 1
        elif info.is_clang:
            row(name, f"{info.path} is Apple Clang, not GCC: install GCC from the Classic pack", "warn")
        else:
            row(name, f"GCC {info.version}  ({info.path})")
    dbg = toolchain.find_debugger()
    row("debugger", dbg or "not found (cdk debug needs GDB, or LLDB on macOS)", "ok" if dbg else "warn")
    for tool in ("cmake", "ninja"):
        path = system.find_tool(tool)
        row(tool, path or "not found (only needed for CMake projects)", "ok" if path else "warn")
    row("memory checks", "available (--san)" if toolchain.sanitizers_supported()
        else "not with MinGW GCC on Windows", "ok" if toolchain.sanitizers_supported() else "warn")
    if not system.IS_WINDOWS:
        helper = toolchain.memory_helper()
        row("memory figure", "ready" if helper else "could not build the helper (no peak memory shown)",
            "ok" if helper else "warn")
    for warning in system.path_conflicts():
        row("PATH", warning, "warn")
    from . import cli_install
    on_path = shutil.which("cdk")
    row("cdk on PATH", on_path or f"no: run  {cli_install.self_command()} install-cli", "ok" if on_path else "warn")
    settings = system.APP_DIR / "launcher.json"
    row("settings", f"{settings}" if settings.exists() else "launcher defaults (the launcher was never opened)")
    return 1 if problems else 0


# ------------------------------------------------------------------ arguments
COMMANDS = {}      # name -> (handler, aliases); filled by build_parser
HELP = {}          # name -> one-line help, for tab completion


def _file_arg(p: argparse.ArgumentParser) -> None:
    p.add_argument("file", nargs="?", help="a path, or letters of the file name (bv -> bfs_v2.cpp); "
                                           "nothing: the file last run here")


def _build_opts(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("build options (default: the launcher's settings)")
    g.add_argument("-s", "--std", metavar="STD", help="standard: 17, 20, c++23, gnu++17, c11...")
    g.add_argument("-O", dest="opt", metavar="LEVEL", help="optimisation: -O0, -Og, -O2, -O3")
    g.add_argument("--san", action=argparse.BooleanOptionalAction, default=None,
                   help="memory checks (AddressSanitizer + UBSan, Linux and macOS)")
    g.add_argument("--whole", action="store_true", help="compile every source file of the folder")
    g.add_argument("--flags", metavar="TEXT", help='extra GCC flags, e.g. --flags "-DLOCAL -march=native"')
    g.add_argument("--rebuild", action="store_true", help="build even if nothing changed")
    g.add_argument("-v", "--verbose", action="store_true", help="show the GCC command")


def _run_opts(p: argparse.ArgumentParser, limit: bool = True, runs: bool = False) -> None:
    p.add_argument("-i", "--input", metavar="FILE",
                   help="send FILE to the program's stdin (or write it to the file it reads, USACO style)")
    p.add_argument("-p", "--paste", action="store_true",
                   help="send the clipboard instead: copy the sample from the problem's page, then cdk -p")
    if limit:
        p.add_argument("-t", "--time-limit", type=float, metavar="SEC", help="stop the program after SEC seconds")
    if runs:
        p.add_argument("-n", "--runs", type=int, metavar="N", help="how many runs (default: 10)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG, formatter_class=argparse.RawDescriptionHelpFormatter,
        description="C/C++ DevKit from the terminal: build and run C and C++ files with GCC.",
        epilog=("examples:\n"
                "  cdk                     run the file last run here (or choose one)\n"
                "  cdk bv                  run the file whose name best matches 'bv'\n"
                "  cdk run main.cpp -- 5   run with the argument 5\n"
                "  cdk r -O2 -s 17 sol     run sol.cpp built with -O2 -std=c++17\n"
                "  cdk test                judge every sample (1.in/1.out, tests/...)\n"
                "  cdk -p sol              run sol.cpp with the clipboard as its input\n"
                "  cdk watch -T            re-test on every save\n"
                "  cdk cmd sol             print the GCC command for sol.cpp\n"
                "Everything after -- goes to your program. Messages go to stderr, the program's output to stdout."))
    parser.add_argument("-V", "--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument("--color", choices=("auto", "always", "never"), default="auto", help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    def add(name, handler, help_text, aliases=()):
        p = sub.add_parser(name, aliases=list(aliases), help=help_text, description=help_text)
        p.set_defaults(handler=handler)
        COMMANDS[name] = (handler, tuple(aliases))
        HELP[name] = help_text
        return p

    p = add("run", cmd_run, "build if needed, then run in this terminal", ("r",))
    _file_arg(p); _build_opts(p); _run_opts(p)
    p.add_argument("-q", "--quiet", action="store_true", help="only the program's output and errors")

    p = add("build", cmd_build, "compile only (always), into build/", ("b",))
    _file_arg(p); _build_opts(p)

    p = add("cmd", cmd_cmd, "print the GCC command, without building")
    _file_arg(p); _build_opts(p)
    p.add_argument("--for", dest="mode", choices=sorted(CMD_MODES), default="run",
                   help="the command of another build: exe, debug, asm, vec (default: run)")

    p = add("test", cmd_test, "run every sample and give each a judge's verdict", ("t",))
    _file_arg(p); _build_opts(p)
    p.add_argument("-t", "--time-limit", type=float, metavar="SEC", help="per test (default: 10)")

    p = add("watch", cmd_watch, "rebuild and run (or test) every time you save", ("w",))
    _file_arg(p); _build_opts(p); _run_opts(p)
    p.add_argument("-T", "--test", action="store_true", help="judge the samples instead of running")
    p.add_argument("--no-clear", action="store_true", help="keep earlier runs on the screen")

    p = add("bench", cmd_bench, "time several runs, output hidden")
    _file_arg(p); _build_opts(p); _run_opts(p, limit=False, runs=True)

    p = add("compare", cmd_compare, "time the program at -O0, -O2 and -O3")
    _file_arg(p); _build_opts(p); _run_opts(p, limit=False, runs=True)

    p = add("asm", cmd_asm, "show the assembly, each source line above its instructions", ("a",))
    _file_arg(p); _build_opts(p)

    p = add("vec", cmd_vec, "which loops GCC vectorised (SIMD), and why not the others")
    _file_arg(p); _build_opts(p)

    p = add("debug", cmd_debug, "build a -O0 -g copy and open it in GDB (LLDB on macOS)", ("d",))
    _file_arg(p); _build_opts(p)

    p = add("exe", cmd_exe, "make a standalone executable in dist/")
    _file_arg(p); _build_opts(p)

    p = add("new", cmd_new, "create a file from a template", ("n",))
    p.add_argument("name", nargs="?", help="file name, e.g. sol.cpp or hello.c")
    p.add_argument("-t", "--template", metavar="KEY", help="template key (see --list)")
    p.add_argument("--list", action="store_true", help="list the templates")
    p.add_argument("--force", action="store_true", help="replace an existing file")

    p = add("list", cmd_list, "list the files with a main() under this folder", ("ls",))
    p.add_argument("folder", nargs="?", help="another folder")

    add("doctor", cmd_doctor, "check GCC, the debugger and the PATH")

    from . import cli_completion
    p = add("completion", cmd_completion, "print a tab-completion script for bash, zsh or PowerShell")
    p.add_argument("shell", choices=cli_completion.SHELLS)

    from . import cli_install
    p = add("install-cli", cli_install.cmd_install, "put the cdk command on your PATH")
    p.add_argument("--dry-run", action="store_true", help="say what would change, change nothing")
    p = add("uninstall-cli", cli_install.cmd_uninstall, "take the cdk command off your PATH")
    p.add_argument("--dry-run", action="store_true", help="say what would change, change nothing")
    return parser


def split_program_args(argv: list[str]) -> tuple[list[str], list[str]]:
    """cdk's own arguments, and the program's (everything after the first --)."""
    if "--" in argv:
        i = argv.index("--")
        return argv[:i], argv[i + 1:]
    return argv, []


def normalise(argv: list[str], parser: argparse.ArgumentParser) -> list[str]:
    """`cdk` alone and `cdk <file>` mean `cdk run`, so the shortest command is the common one."""
    known = {name for name, (_, aliases) in COMMANDS.items()} | {a for _, al in COMMANDS.values() for a in al}
    top_level = {"-h", "--help", "-V", "--version"}
    color = [a for a in argv if a.startswith("--color")]
    rest = [a for a in argv if not a.startswith("--color")]
    if not rest:
        return color + ["run"]
    first = rest[0]
    if first in known or first in top_level:
        return color + rest
    return color + ["run", *rest]


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    own, program_args = split_program_args(argv)
    parser = build_parser()
    args = parser.parse_args(normalise(own, parser))
    Style.setup({"always": True, "never": False}.get(args.color))
    args.program_args = program_args
    try:
        return args.handler(args)
    except CliError as exc:
        err(str(exc))
        return exc.code
    except KeyboardInterrupt:
        say()
        return system.EXIT_CANCELLED


if __name__ == "__main__":
    sys.exit(main())
