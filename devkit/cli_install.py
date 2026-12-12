"""Puts the cdk command on the PATH, and takes it off again. No administrator rights needed.

Windows: a one-line cdk.cmd in %USERPROFILE%\\.cdevkit\\bin, which forwards to the cdk.cmd in
    this folder, and that bin folder added at the end of the *user* PATH (the registry, not
    setx, which cuts PATH at 1024 characters).
macOS and Linux: a link ~/.local/bin/cdk to the cdk script in this folder, and, when
    ~/.local/bin is not on PATH yet, one marked line in the shell's start-up file
    (~/.zshrc for zsh, the default on macOS; ~/.bashrc or ~/.bash_profile for bash;
    a conf.d file for fish; ~/.profile otherwise).
Open a new terminal afterwards: terminals that are already open keep the old PATH.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import system

ROOT = Path(__file__).resolve().parents[1]           # the DevKit folder (cdk, cdk.cmd, launcher...)
MARKER = "# Added by C/C++ DevKit (cdk)"
WIN_BIN = system.APP_DIR / "bin"
POSIX_BIN = Path.home() / ".local" / "bin"


def say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def self_command() -> str:
    """How to start cdk before it is on PATH."""
    return f'"{ROOT / "cdk.cmd"}"' if system.IS_WINDOWS else str(ROOT / "cdk")


# ------------------------------------------------------------------ Windows
def windows_shim() -> str:
    return f'@"{ROOT / "cdk.cmd"}" %*\r\n'


def append_path_entry(value: str, directory: str) -> str:
    """`value` with `directory` added at the end, unless it is there already. At the end:
    cdk must not change which gcc.exe Windows finds first."""
    target = system._norm(directory)
    parts = [p for p in value.split(";") if p.strip()]
    if any(system._norm(p) == target for p in parts):
        return value
    return ";".join([*parts, directory])


def remove_path_entry(value: str, directory: str) -> str:
    target = system._norm(directory)
    return ";".join(p for p in value.split(";") if p.strip() and system._norm(p) != target)


def _write_user_path(value: str, kind: int) -> None:
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "Path", 0, kind or winreg.REG_EXPAND_SZ, value)
    result = ctypes.c_ulong()                  # tell Explorer and new terminals that PATH changed
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, ctypes.byref(result))


def install_windows(dry: bool) -> bool:
    shim = WIN_BIN / "cdk.cmd"
    value, kind = system._read_registry_path(user=True)
    new_value = append_path_entry(value, str(WIN_BIN))
    if dry:
        say(f"would write {shim}")
        say(f"would add {WIN_BIN} to your user PATH" if new_value != value else f"{WIN_BIN} is already on PATH")
        return False
    WIN_BIN.mkdir(parents=True, exist_ok=True)
    shim.write_text(windows_shim(), encoding="utf-8", newline="")
    say(f"✓ Wrote {shim}")
    if new_value != value:
        _write_user_path(new_value, kind)
        say(f"✓ Added {WIN_BIN} to your user PATH")
        return True
    say(f"{WIN_BIN} is already on your PATH")
    return False


def uninstall_windows(dry: bool) -> None:
    shim = WIN_BIN / "cdk.cmd"
    value, kind = system._read_registry_path(user=True)
    new_value = remove_path_entry(value, str(WIN_BIN))
    if dry:
        say(f"would remove {shim}" if shim.exists() else f"{shim} is not there")
        say(f"would take {WIN_BIN} off your user PATH" if new_value != value else "nothing to change on PATH")
        return
    if shim.exists():
        shim.unlink()
        say(f"✓ Removed {shim}")
    # The folder also holds other DevKit helpers on some systems: only the PATH entry goes,
    # and only if nothing else of ours needs it there.
    if new_value != value and not any(WIN_BIN.glob("*.cmd")):
        _write_user_path(new_value, kind)
        say(f"✓ Took {WIN_BIN} off your user PATH")


# ------------------------------------------------------------------ macOS and Linux
def shell_file(shell: str | None = None, home: Path | None = None) -> Path:
    """The start-up file of the user's login shell, where PATH lines belong.
    shell=None reads $SHELL; an empty string means "no known shell" (~/.profile)."""
    home = home or Path.home()
    name = Path(os.environ.get("SHELL", "") if shell is None else shell).name
    if name == "zsh":
        return home / ".zshrc"
    if name == "bash":
        return home / (".bash_profile" if system.IS_MAC else ".bashrc")
    if name == "fish":
        return home / ".config" / "fish" / "conf.d" / "cdevkit.fish"
    return home / ".profile"


def path_line(rc_file: Path) -> str:
    if rc_file.suffix == ".fish":
        return f"fish_add_path -g $HOME/.local/bin  {MARKER}\n"
    return f'export PATH="$HOME/.local/bin:$PATH"  {MARKER}\n'


def on_path(directory: Path, path_value: str | None = None) -> bool:
    value = os.environ.get("PATH", "") if path_value is None else path_value
    target = os.path.realpath(directory)
    return any(os.path.realpath(os.path.expanduser(p)) == target for p in value.split(os.pathsep) if p)


def add_line(rc_file: Path, line: str) -> bool:
    """Append `line` unless a line with MARKER is already there. True if the file changed."""
    try:
        text = rc_file.read_text(encoding="utf-8")
    except OSError:
        text = ""
    if MARKER in text:
        return False
    rc_file.parent.mkdir(parents=True, exist_ok=True)
    with rc_file.open("a", encoding="utf-8") as fh:
        fh.write(("" if not text or text.endswith("\n") else "\n") + line)
    return True


def remove_lines(rc_file: Path) -> bool:
    try:
        text = rc_file.read_text(encoding="utf-8")
    except OSError:
        return False
    kept = [ln for ln in text.splitlines(keepends=True) if MARKER not in ln]
    if len(kept) == len(text.splitlines(keepends=True)):
        return False
    rc_file.write_text("".join(kept), encoding="utf-8")
    return True


def install_posix(dry: bool) -> bool:
    target = ROOT / "cdk"
    link = POSIX_BIN / "cdk"
    if link.is_symlink() or link.exists():
        if link.resolve() == target.resolve():
            say(f"{link} already points to {target}")
        else:
            raise SystemExit(f"error: {link} already exists and is something else ({link.resolve()}). "
                             f"Remove it first if you want the DevKit's cdk there.")
    elif dry:
        say(f"would link {link} -> {target}")
    else:
        if not os.access(target, os.X_OK):
            target.chmod(target.stat().st_mode | 0o111)
        POSIX_BIN.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
        say(f"✓ Linked {link} -> {target}")
    if on_path(POSIX_BIN):
        say(f"{POSIX_BIN} is already on your PATH")
        return False
    rc_file = shell_file()
    if dry:
        say(f"would add {POSIX_BIN} to PATH in {rc_file}")
        return False
    if add_line(rc_file, path_line(rc_file)):
        say(f"✓ Added {POSIX_BIN} to PATH in {rc_file}")
        return True
    say(f"{rc_file} already adds {POSIX_BIN} to PATH")
    return True


def uninstall_posix(dry: bool) -> None:
    link = POSIX_BIN / "cdk"
    if link.is_symlink() and link.resolve() == (ROOT / "cdk").resolve():
        if dry:
            say(f"would remove {link}")
        else:
            link.unlink()
            say(f"✓ Removed {link}")
    else:
        say(f"{link} is not the DevKit's cdk; left alone")
    for rc_file in {shell_file(s) for s in ("zsh", "bash", "fish", "sh")}:
        if dry:
            try:
                if MARKER in rc_file.read_text(encoding="utf-8"):
                    say(f"would remove the DevKit line from {rc_file}")
            except OSError:
                pass
        elif remove_lines(rc_file):
            say(f"✓ Removed the DevKit line from {rc_file}")


# ------------------------------------------------------------------ commands
def cmd_install(args: argparse.Namespace) -> int:
    changed = install_windows(args.dry_run) if system.IS_WINDOWS else install_posix(args.dry_run)
    if not args.dry_run:
        if changed:
            say("Open a new terminal, then type:  cdk doctor")
        else:
            say("Done. Type:  cdk doctor")
        say("Tab completion (optional): cdk completion " + ("powershell" if system.IS_WINDOWS else "bash")
            + "  prints the script and where to put it")
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    if system.IS_WINDOWS:
        uninstall_windows(args.dry_run)
    else:
        uninstall_posix(args.dry_run)
    return 0
