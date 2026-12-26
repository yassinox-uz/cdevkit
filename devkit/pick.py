"""Which file does the user mean? File finding for the cdk command line.

    cdk run main.cpp     a path: that file
    cdk run bv           letters of the name, in order: the best match (bfs_v2.cpp)
    cdk run              the file last run in this folder, or the only one with main()

When two files match equally well, or nothing was typed and there are several
candidates, a numbered list is shown and you pick one (in a terminal), or the
command stops and lists them (in a script). Pure logic plus plain input(), no Qt.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Callable

from . import fuzzy, languages, project, system, toolchain

STATE = system.APP_DIR / "cli.json"     # {"last": {folder: file}}: separate from the launcher's settings
SHOWN = 20                              # files listed at most in the picker


class PickError(Exception):
    """No file could be chosen. The message says why and what to type instead."""


def runnable_files(root: Path) -> list[Path]:
    """Every C, C++ or D file under `root` that defines main(), with the explorer's rules
    (build/, dist/, hidden folders skipped). Sorted by path."""
    scanner = project.Scanner()
    scan = scanner.scan(root)
    out = [f.path for f in scan.root.files() if f.kind in languages.LANGUAGES
           and (f.runnable or scanner.runnable(f.path))]       # the second read has no time budget
    return sorted(out, key=lambda p: str(p).lower())


# ------------------------------------------------------------------ last file per folder
def _load_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def last_file(root: Path) -> Path | None:
    raw = _load_state().get("last", {}).get(str(root))
    p = Path(raw) if raw else None
    return p if p and p.is_file() else None


def remember(root: Path, file: Path) -> None:
    state = _load_state()
    last = state.setdefault("last", {})
    last[str(root)] = str(file)
    if len(last) > 200:                       # keep the newest 200 folders
        for key in list(last)[:-200]:
            del last[key]
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except OSError:
        pass


# ------------------------------------------------------------------ resolving
def _rel(p: Path, root: Path) -> str:
    return fuzzy.relative(str(p), str(root)).replace("\\", "/")


def resolve(query: str | None, root: Path, *, interactive: bool | None = None,
            ask: Callable[[str], str] = input, out=None, use_last: bool = True) -> Path:
    """The file `query` names, searched under `root`. Raises PickError."""
    out = out or sys.stderr
    if interactive is None:
        interactive = sys.stdin.isatty() and sys.stderr.isatty()
    root = root.resolve()
    if query:
        direct = Path(query).expanduser()
        if not direct.is_absolute():
            direct = root / direct
        if direct.is_file():
            if toolchain.detect_language(direct) is None:
                raise PickError(f"{query} is not a {languages.names()} source file ({languages.extension_list()}).")
            return direct.resolve()
        if direct.is_dir():
            return resolve(None, direct, interactive=interactive, ask=ask, out=out, use_last=use_last)

    files = runnable_files(root)
    if not query:
        last = last_file(root) if use_last else None
        if last:
            return last
        if len(files) == 1:
            return files[0]
        if not files:
            raise PickError(f"No {languages.names()} file with a main() in {root}.\n"
                            f"Create one with:  cdk new main.cpp")
        return choose(files, root, "Several files can run here.", interactive, ask, out)

    ranked = fuzzy.rank(query, [_rel(p, root) for p in files])
    if not ranked:
        names = ", ".join(_rel(p, root) for p in files[:8]) or "none"
        raise PickError(f"No file here matches '{query}'. Files with a main(): {names}")
    by_rel = {_rel(p, root): p for p in files}
    top = ranked[0][0]
    tied = [by_rel[rel] for score, rel in ranked if score == top]
    if len(tied) == 1:
        return tied[0]
    tied.sort(key=lambda p: (len(p.parts), str(p).lower()))   # the shallower one first
    return choose(tied, root, f"'{query}' matches several files equally well.", interactive, ask, out)


def choose(files: list[Path], root: Path, why: str, interactive: bool,
           ask: Callable[[str], str], out) -> Path:
    """A numbered list. Type a number, Enter for the first, or more letters to narrow it."""
    shown = files
    while True:
        if not interactive:
            listing = "\n".join(f"  {_rel(p, root)}" for p in shown[:SHOWN])
            raise PickError(f"{why} Name one of them:\n{listing}")
        print(why, file=out)
        for i, p in enumerate(shown[:SHOWN], start=1):
            print(f"  {i:>2}  {_rel(p, root)}", file=out)
        if len(shown) > SHOWN:
            print(f"      ... and {len(shown) - SHOWN} more: type letters of the name to narrow the list", file=out)
        try:
            answer = ask("Number, letters of the name, or Enter for 1: ").strip()
        except (EOFError, KeyboardInterrupt):
            print(file=out)
            raise PickError("Cancelled.") from None
        if not answer:
            return shown[0]
        if answer.isdigit() and 1 <= int(answer) <= min(len(shown), SHOWN):
            return shown[int(answer) - 1]
        ranked = fuzzy.rank(answer, [_rel(p, root) for p in shown])
        by_rel = {_rel(p, root): p for p in shown}
        if len(ranked) == 1:
            return by_rel[ranked[0][1]]
        if ranked:
            shown = [by_rel[rel] for _, rel in ranked]
            why = f"{len(shown)} files match '{answer}'."
        else:
            why = f"Nothing matches '{answer}'."
