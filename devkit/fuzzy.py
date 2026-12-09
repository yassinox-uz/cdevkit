"""Fuzzy matching, shared by the launcher's Ctrl+K palette and the cdk command line.

Pure logic, no Qt, so it is easy to test. A query matches a text when its letters
appear in the text in the same order ("bv" matches "bfs_v2.cpp").
"""

from __future__ import annotations

import os

_SEPARATORS = "/\\_-. "


def fuzzy_score(query: str, text: str) -> int | None:
    """Higher is better; None when the letters of query do not appear in order in text.
    Used for the palette's titles: a prefix beats a substring, which beats scattered letters."""
    q, t = query.lower().strip(), text.lower()
    if not q:
        return 0
    if t.startswith(q):
        return 1000 - len(t)
    i = t.find(q)
    if i >= 0:
        return 700 - i - len(t) // 4
    pos, score, last = 0, 300, -1
    for ch in q:
        j = t.find(ch, pos)
        if j < 0:
            return None
        score -= (j - last - 1) * 3                  # gaps cost, neighbours are free
        last, pos = j, j + 1
    return score - len(t) // 4


def _word_starts(text: str) -> list[bool]:
    """True where a word starts: at 0, after a separator, or at a capital after a small letter."""
    starts = []
    for i, ch in enumerate(text):
        prev = text[i - 1] if i else ""
        starts.append(i == 0 or prev in _SEPARATORS or (ch.isupper() and prev.islower())
                      or (ch.isdigit() and not prev.isdigit()))
    return starts


WORD_START = 8       # a letter typed at the start of a word: "bv" -> [b]fs_[v]2
NEXT_TO = 5          # a letter right after the previous match: "ma" -> [ma]in
GAP = 1              # each letter skipped between two matches


def best_alignment(query: str, text: str) -> int | None:
    """Score of the best way to place the letters of `query`, in order, inside `text`.

    Dynamic programming: best[i][j] is the best score with query letter i placed at
    text position j. Every placed letter earns 1, plus WORD_START at a word start, plus
    NEXT_TO right after the previous letter; skipped letters cost GAP each.
    None when the letters do not all appear in order."""
    q, t = query.lower(), text.lower()
    if not q:
        return 0
    starts = _word_starts(text)
    n = len(t)
    neg = None
    prev: list[int | None] = [neg] * n
    for i, ch in enumerate(q):
        cur: list[int | None] = [neg] * n
        best_before: int | None = None           # max over k < j of prev[k] + GAP * k
        for j in range(n):
            if i and j and prev[j - 1] is not None:
                cand = prev[j - 1] + GAP * (j - 1)
                best_before = cand if best_before is None or cand > best_before else best_before
            if t[j] != ch:
                continue
            gain = 1 + (WORD_START if starts[j] else 0)
            if i == 0:
                cur[j] = gain - GAP * j // 4      # a late first letter costs a little
                continue
            options = []
            if best_before is not None:          # previous letter somewhere before j-1 ... j-1
                options.append(best_before - GAP * (j - 1) + gain)
            if j and prev[j - 1] is not None:
                options.append(prev[j - 1] + gain + NEXT_TO)
            if options:
                cur[j] = max(options)
        prev = cur
    found = [s for s in prev if s is not None]
    return max(found) if found else None


def path_score(query: str, rel_path: str) -> int | None:
    """How well `query` names the file at `rel_path` (relative, "/" or "\\" separated).

    Typing part of the file name is the usual case, so a match inside the name gets a
    bonus over one that needs the folder names; an exact name or a name prefix gets more."""
    query = query.strip()
    if not query:
        return 0
    rel = rel_path.replace("\\", "/")
    name = rel.rsplit("/", 1)[-1]
    stem = name.rsplit(".", 1)[0] if "." in name[1:] else name
    q = query.lower().replace("\\", "/")
    scores = []
    in_name = best_alignment(q, name)
    if in_name is not None:
        bonus = 20
        if q in (stem.lower(), name.lower()):
            bonus += 100
        elif stem.lower().startswith(q):
            bonus += 30
        scores.append(in_name + bonus - len(name) // 8)
    whole = best_alignment(q, rel)
    if whole is not None:
        scores.append(whole - len(rel) // 8)
    return max(scores) if scores else None


def rank(query: str, paths: list[str]) -> list[tuple[int, str]]:
    """(score, path) for every path that matches, best first; equal scores keep the given order."""
    scored = [(s, p) for p in paths if (s := path_score(query, p)) is not None]
    return sorted(scored, key=lambda sp: -sp[0])


def relative(path: str, root: str) -> str:
    try:
        return os.path.relpath(path, root)
    except ValueError:                           # another drive on Windows
        return path
