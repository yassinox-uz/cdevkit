"""Text logic behind the built-in editor and the two "look inside" run modes.

No Qt here, so every function can be tested on its own:
  * editing helpers: the indent of a new line, toggling // comments, the indent of a closing brace;
  * diagnostics: GCC's "file:line:col: error: message" lines, for the editor's underlines;
  * assembly: GCC's .s output cleaned for reading, with the source line above its instructions;
  * vectorisation: GCC's -fopt-info report summed up per loop.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

INDENT = "    "

# ------------------------------------------------------------------ editing


def leading(line: str) -> str:
    return line[: len(line) - len(line.lstrip(" \t"))]


def strip_line_comment(line: str) -> str:
    """The line without a trailing // comment (a // inside a string is kept)."""
    in_str: str | None = None
    i = 0
    while i < len(line):
        c = line[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == in_str:
                in_str = None
        elif c in "\"'":
            in_str = c
        elif line.startswith("//", i):
            return line[:i]
        i += 1
    return line


_LABEL = re.compile(r"^\s*(public|private|protected|default)\s*:\s*$|^\s*case\b.*:\s*$")


def indent_after(line: str) -> str:
    """The indent for the line typed after `line` (when Enter is pressed at its end)."""
    base = leading(line)
    code = strip_line_comment(line).rstrip()
    if code.endswith(("{", "(", "[")) or _LABEL.match(code):
        return base + INDENT
    return base


def dedent_for_closer(line_before_cursor: str) -> str | None:
    """Typing } on a line that has only spaces so far: the new, smaller indent. None: leave it."""
    if line_before_cursor.strip():
        return None
    width = len(line_before_cursor.expandtabs(4))
    return " " * max(0, width - len(INDENT))


def toggle_comment(lines: list[str]) -> list[str]:
    """Ctrl+/: comment every line with //, or uncomment them if they all are commented.
    The // goes at the smallest indent of the block, so the code stays aligned."""
    code = [ln for ln in lines if ln.strip()]
    if not code:
        return list(lines)
    if all(ln.lstrip().startswith("//") for ln in code):
        out = []
        for ln in lines:
            if ln.strip():
                pre = leading(ln)
                rest = ln[len(pre) + 2:]
                out.append(pre + (rest[1:] if rest.startswith(" ") else rest))
            else:
                out.append(ln)
        return out
    col = min(len(leading(ln)) for ln in code)
    return [ln[:col] + "// " + ln[col:] if ln.strip() else ln for ln in lines]


# -------------------------------------------------------------- diagnostics
@dataclass(frozen=True)
class Diagnostic:
    line: int            # 1-based
    column: int          # 1-based, 0 when GCC gave none
    severity: str        # "error", "warning" or "note"
    message: str


_DIAG = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:\n]+?):(?P<line>\d+)(?::(?P<col>\d+))?:\s*"
                   r"(?P<sev>fatal error|error|warning|note):\s*(?P<msg>.*)$")


def _same_file(name: str, target: Path, cwd: Path) -> bool:
    p = Path(name)
    if not p.is_absolute():
        p = cwd / p
    try:
        return p.resolve() == target.resolve()
    except OSError:
        return False


def parse_diagnostics(lines: list[str], target: Path, cwd: Path | None = None) -> list[Diagnostic]:
    """GCC messages about `target`, at most one per line (the most serious wins; errors
    before warnings before notes). Messages about other files (headers) are left out."""
    cwd = cwd or target.parent
    rank = {"error": 0, "warning": 1, "note": 2}
    best: dict[int, Diagnostic] = {}
    for raw in lines:
        m = _DIAG.match(raw.strip())
        if not m or not _same_file(m.group("file"), target, cwd):
            continue
        sev = "error" if m.group("sev") == "fatal error" else m.group("sev")
        d = Diagnostic(int(m.group("line")), int(m.group("col") or 0), sev, m.group("msg").strip())
        old = best.get(d.line)
        if old is None or rank[d.severity] < rank[old.severity]:
            best[d.line] = d
    return [best[k] for k in sorted(best)]


# ----------------------------------------------------------------- assembly
_FILE_DIRECTIVE = re.compile(r'^\s*\.file\s+(\d+)\s+"([^"]*)"(?:\s+"([^"]*)")?')
_HASH_COMMENT = re.compile(r"#(?![-0-9:])")
_LOC = re.compile(r"^\s*\.loc\s+(\d+)\s+(\d+)")
# GCC's (.L2, L2 on macOS), and LLVM's on macOS (LBB0_1, Ltmp3, Lfunc_begin0), which LDC writes.
_LOCAL_LABEL = re.compile(r"\.L\w+|\bL(?:[A-Z]*\d+(?:_\d+)?|tmp\d+|func_\w+|loh\d+)\b")
_LABEL_LINE = re.compile(r'^"?([A-Za-z_.$][\w.$@]*)"?:\s*(?:[#;].*)?$')   # GCC 16 on Windows writes "name":
_SECTION = re.compile(r"^\.(text|data|bss)\b|^\.section\s+(\S+)")


def clean_assembly(text: str, source: Path, max_lines: int = 4000) -> list[str]:
    """GCC's .s file made readable.

    Directives (.cfi_*, .section, .p2align, .seh_*, .def...) and comments are dropped,
    local labels are kept only where something jumps to them, and every time the code
    moves to another line of `source`, that line is printed above as  `; 12: code`.
    Functions with no instruction from `source` (inlined library code) are left out."""
    src_lines = []
    try:
        src_lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        pass
    our_files: set[str] = set()
    raw = text.splitlines()
    for ln in raw:
        m = _FILE_DIRECTIVE.match(ln)
        if m:
            name = m.group(3) or m.group(2)
            if Path(name).name == source.name:
                our_files.add(m.group(1))

    if not our_files:                              # no numbered .file lines: assume the main file is 1
        our_files = {"1"}
    used_local: set[str] = set()
    for ln in raw:
        s = ln.strip()
        if s and not s.startswith(".") and not _LABEL_LINE.match(s):
            used_local.update(_LOCAL_LABEL.findall(s))

    functions: list[tuple[str, list[str], bool]] = []   # (name, lines, has our code)
    name, body, ours, last_src = "", [], False, -1
    pending_src: int | None = None
    is_stmt, statement_waiting = True, False       # .loc ... is_stmt 0/1 stays set until changed

    def close():
        if name and body:
            functions.append((name, body, ours))

    in_code = True                                 # inside .text, not data or notes
    for ln in raw:
        # "#1" and "#:lo12:x" are numbers on ARM, not comments.
        s = _HASH_COMMENT.split(ln, maxsplit=1)[0].rstrip() if not ln.lstrip().startswith("#") else ""
        st = s.strip()
        if not st:
            continue
        sec = _SECTION.match(st)
        if sec:
            # ".section .text.main" on Linux and Windows, ".section __TEXT,__text" from LLVM on macOS.
            in_code = sec.group(1) == "text" or (sec.group(2) or "").startswith((".text", "__TEXT,__text"))
            continue
        if not in_code:
            continue
        m = _LOC.match(st)
        if m:
            if "is_stmt" in st:
                is_stmt = "is_stmt 1" in st
            # macOS can follow a statement's .loc with an "is_stmt 0" one before any instruction:
            # the statement still waiting for its first instruction keeps it.
            if statement_waiting and not is_stmt:
                continue
            if m.group(1) in our_files:
                pending_src = int(m.group(2))
            else:
                pending_src = None
            statement_waiting = is_stmt and pending_src is not None
            continue
        if st.startswith("."):
            lab = _LABEL_LINE.match(st)
            if lab and lab.group(1) in used_local and not lab.group(1).startswith(".LC"):
                body.append(f"{lab.group(1)}:")
            continue
        lab = _LABEL_LINE.match(st)
        if lab and _LOCAL_LABEL.fullmatch(lab.group(1)):    # macOS local label: no dot
            if lab.group(1) in used_local and not lab.group(1).startswith("LC"):
                body.append(f"{lab.group(1)}:")
            continue
        if lab:                                    # a new function (or global symbol)
            close()
            name, body, ours, last_src = lab.group(1), [], False, -1
            pending_src, statement_waiting = None, False
            continue
        statement_waiting = False                  # this instruction takes the pending line
        if pending_src is not None and pending_src != last_src:
            code = src_lines[pending_src - 1].strip() if 0 < pending_src <= len(src_lines) else ""
            body.append(f"    ; {pending_src}: {code}")
            last_src = pending_src
            ours = True
        body.append("        " + " ".join(st.split()))
    close()

    out: list[str] = []
    for fname, lines, has_ours in functions:
        if not has_ours:
            continue
        if out:
            out.append("")
        out.append(f"{fname}:")
        out.extend(lines)
    if len(out) > max_lines:
        out = out[:max_lines] + [f"... {len(out) - max_lines} more lines not shown."]
    return out


# ------------------------------------------------------------ vectorisation
_VEC = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:\n]+?):(?P<line>\d+):(?P<col>\d+):\s*"
                  r"(?P<kind>optimized|missed|note):\s*(?P<msg>.*)$")


@dataclass
class LoopReport:
    line: int
    vectorised: bool
    detail: str          # "16 byte vectors" or the first reason it was not
    code: str


def vectorisation_report(lines: list[str], source: Path, cwd: Path | None = None) -> list[LoopReport]:
    """One entry per source line that holds a loop GCC looked at. A loop counts as
    vectorised if any version of it was (GCC often reports a loop several times:
    the main body, the remainder, an inlined copy)."""
    cwd = cwd or source.parent
    try:
        src = source.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        src = []
    loops: dict[int, LoopReport] = {}
    reasons: dict[int, str] = {}
    for raw in lines:
        m = _VEC.match(raw.strip())
        if not m or not _same_file(m.group("file"), source, cwd):
            continue
        n, msg = int(m.group("line")), m.group("msg")
        if n == 0:                                 # GDC: a loop of its own, such as an array's set-up
            continue
        code = src[n - 1].strip() if n <= len(src) else ""
        if m.group("kind") == "optimized" and "vectorized" in msg:
            width = re.search(r"using (\d+ byte vectors)", msg)
            detail = width.group(1) if width else "vectorised"
            old = loops.get(n)
            if not (old and old.vectorised):
                loops[n] = LoopReport(n, True, detail, code)
        elif m.group("kind") == "missed":
            if "couldn't vectorize loop" in msg:
                if n not in loops:
                    loops[n] = LoopReport(n, False, "", code)
            if msg.startswith("not vectorized:"):
                reasons.setdefault(n, msg[len("not vectorized:"):].strip())
    # A reason is reported at the line of the statement that blocks it, often inside the
    # loop: give each missed loop the first reason at or below its own line.
    for n, rep in loops.items():
        if not rep.vectorised:
            near = [k for k in sorted(reasons) if k >= n]
            rep.detail = reasons.get(n) or (reasons[near[0]] if near else "no reason given")
    return [loops[k] for k in sorted(loops)]


_EXPLAIN = [
    ("complicated access pattern", "the loop reads or writes memory in an order GCC cannot follow"),
    ("no vectype", "GCC found no vector instruction for this type at this -O level (try -O3)"),
    ("control flow in loop", "an if or a break inside the loop"),
    ("number of iterations cannot be computed", "the loop may stop early (break, return, a changing bound)"),
    ("possible alias", "two pointers might overlap: mark them __restrict__"),
    ("possible dependence", "one step may need the result of an earlier step"),
    ("unsupported use in stmt", "a running total in an order that must be kept (floating point)"),
    ("not vectorized: loop nest containing two or more consecutive inner loops", "two inner loops"),
    ("function call", "a call to a function that is not inlined"),
    ("relevant stmt not supported", "an operation with no vector version (a call, a division of integers...)"),
]


def explain_reason(reason: str) -> str:
    low = reason.lower()
    for key, text in _EXPLAIN:
        if key in low:
            return text
    return reason


# ------------------------------------------------------------------ brackets
_OPEN, _CLOSE = "([{", ")]}"


def matching_bracket(text: str, pos: int, window: int = 20000) -> tuple[int, int] | None:
    """The bracket next to the cursor (after it first, then before it) and its partner, as
    two positions in `text`; None if there is none. Brackets inside strings and comments do
    not count. Only `window` characters on each side are searched, so it stays instant."""
    from .signatures import _strip_comments_and_strings
    lo = max(0, pos - window)
    code = _strip_comments_and_strings(text[lo:pos + window])
    p = pos - lo
    for at in (p, p - 1):
        if 0 <= at < len(code) and code[at] in _OPEN + _CLOSE:
            break
    else:
        return None
    ch = code[at]
    if ch in _OPEN:
        partner, step = _CLOSE[_OPEN.index(ch)], 1
    else:
        partner, step = _OPEN[_CLOSE.index(ch)], -1
    depth, i = 0, at
    while 0 <= i < len(code):
        c = code[i]
        if c == ch:
            depth += 1
        elif c == partner:
            depth -= 1
            if depth == 0:
                return at + lo, i + lo
        i += step
    return None


def word_at(line: str, column: int) -> tuple[int, int] | None:
    """Start and end of the identifier touching `column` in `line`, or None."""
    is_word = lambda c: c.isalnum() or c == "_"   # noqa: E731
    start = column
    while start > 0 and is_word(line[start - 1]):
        start -= 1
    end = column
    while end < len(line) and is_word(line[end]):
        end += 1
    if end - start < 1 or line[start].isdigit():
        return None
    return start, end


# ------------------------------------------------------------------ line moves
def move_lines(lines: list[str], first: int, last: int, delta: int) -> tuple[list[str], int, int] | None:
    """Move lines[first..last] one line up (delta=-1) or down (+1), VS Code's Alt+Up / Alt+Down.
    Returns (new lines, new first, new last), or None at the top or the bottom."""
    if delta < 0 and first == 0 or delta > 0 and last >= len(lines) - 1:
        return None
    block = lines[first:last + 1]
    if delta < 0:
        out = lines[:first - 1] + block + [lines[first - 1]] + lines[last + 1:]
        return out, first - 1, last - 1
    out = lines[:first] + [lines[last + 1]] + block + lines[last + 2:]
    return out, first + 1, last + 1


def duplicate_lines(lines: list[str], first: int, last: int, delta: int) -> tuple[list[str], int, int]:
    """Copy lines[first..last] below (delta=+1) or above (-1) them; the copy is selected,
    VS Code's Shift+Alt+Down / Shift+Alt+Up."""
    block = lines[first:last + 1]
    out = lines[:last + 1] + block + lines[last + 1:]
    n = last - first + 1
    return (out, first + n, last + n) if delta > 0 else (out, first, last)
