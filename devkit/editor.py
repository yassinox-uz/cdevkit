"""The launcher's built-in code editor: C, C++ and D colouring, line numbers, error underlines.

It is deliberately small: enough to fix a line and press F5 without leaving the launcher.
VS Code stays one click away for real projects.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QRect, QRegularExpression, QSize, QStringListModel, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor, QFont, QKeySequence, QPainter, QShortcut, QSyntaxHighlighter, QTextCharFormat, QTextCursor,
    QTextDocument, QTextFormat,
)
from PySide6.QtWidgets import (
    QCompleter, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QPlainTextEdit, QTextEdit, QToolTip,
    QVBoxLayout, QWidget,
)

from . import codetools, languages, signatures
from . import qt as ui

MAX_BYTES = 3_000_000          # bigger files open in VS Code instead

# ----------------------------------------------------------------- colours
# Xcode's default themes, so the editor matches the rest of the Mac-style interface.
SYNTAX = {
    "dark": {"keyword": "#ff7ab2", "type": "#dabaff", "string": "#ff8170", "number": "#d9c97c",
             "comment": "#7f8c98", "preproc": "#fd8f3f", "function": "#67b7a4", "gutter": "#6e6e73",
             "current": "#232325"},
    "light": {"keyword": "#9b2393", "type": "#0b4f79", "string": "#c41a16", "number": "#1c00cf",
              "comment": "#5d6c79", "preproc": "#643820", "function": "#326d74", "gutter": "#a1a1a6",
              "current": "#f2f6fc"},
}

C_KEYWORDS = """auto break case const continue default do else enum extern for goto if inline register
restrict return sizeof static struct switch typedef union volatile while _Alignas _Alignof _Atomic _Bool
_Generic _Noreturn _Static_assert _Thread_local alignas alignof bool true false nullptr static_assert
thread_local typeof constexpr""".split()
CPP_KEYWORDS = """alignas alignof and asm auto break case catch class concept const consteval constexpr
constinit const_cast continue co_await co_return co_yield decltype default delete do dynamic_cast else enum
explicit export extern false final for friend goto if import inline module mutable namespace new noexcept
not nullptr operator or override private protected public register reinterpret_cast requires return
sizeof static static_assert static_cast struct switch template this thread_local throw true try typedef
typeid typename union using virtual volatile while""".split()
D_KEYWORDS = """abstract alias align asm assert auto body break case cast catch class const continue debug
default delegate delete deprecated do else enum export extern false final finally for foreach
foreach_reverse function goto if immutable import in inout interface invariant is lazy macro mixin module
new nothrow null out override package pragma private protected public pure ref return scope shared static
struct super switch synchronized template this throw true try typeid typeof union unittest version while
with __gshared __traits __FILE__ __LINE__ __FUNCTION__ safe trusted system nogc property disable""".split()
D_TYPES = """void bool byte ubyte short ushort int uint long ulong cent ucent float double real char wchar
dchar string wstring dstring size_t ptrdiff_t Object Exception Error File Appender Array DList SList
RedBlackTree BinaryHeap Tuple Nullable BigInt SysTime Duration StopWatch""".split()
D_LIBRARY_NAMES = """std core stdio writeln write writef writefln readln readf stdin stdout stderr algorithm
range array string conv format math container typecons random datetime file path exception traits
functional numeric bigint ascii uni utf map filter reduce fold sum sort sorted each iota zip enumerate
chain take drop takeWhile until chunks retro stride cycle repeat only array assocArray split splitter join
joiner strip chomp startsWith endsWith canFind find count countUntil indexOf replace toLower toUpper to
parse text octal length ptr dup idup keys values byKey byValue byKeyValue get require update remove
reserve capacity front back popFront popBack empty save put appender insert insertBack minElement
maxElement min max swap reverse uniq group chunkBy partition topN nextPermutation cartesianProduct
binaryFun lowerBound upperBound equalRange contains gcd lcm abs sqrt pow floor ceil round hypot sin cos tan
exp log log2 log10 isNaN enforce assertThrown tuple nullable uniform dice randomShuffle byLine byLineCopy
byChunk readText exists stringof sizeof init mangleof max_exp epsilon infinity nan opBinary opUnary
opEquals opCmp opIndex opAssign opCall opApply opDispatch toString toHash isIntegral isNumeric
isInputRange isForwardRange isRandomAccessRange hasLength ElementType Unqual formattedRead
setExtension buildPath baseName""".split()
TYPES = """void char short int long float double signed unsigned bool wchar_t char8_t char16_t char32_t
size_t ptrdiff_t int8_t int16_t int32_t int64_t uint8_t uint16_t uint32_t uint64_t FILE std string
vector map set unordered_map unordered_set array pair tuple optional variant span string_view
unique_ptr shared_ptr""".split()
# Names from the standard libraries people type most, offered by the autocomplete.
LIBRARY_NAMES = """cout cin cerr clog endl getline printf scanf puts putchar getchar fgets fprintf sprintf snprintf
fopen fclose fread fwrite malloc calloc realloc free memset memcpy memmove strlen strcpy strncpy strcmp strcat
strchr strstr atoi atof strtol exit abort assert sqrt pow abs fabs floor ceil round sin cos tan exp log log2
log10 hypot rand srand time clock push_back emplace_back pop_back push_front pop_front emplace insert erase
clear size empty begin end rbegin rend front back find count contains reserve resize substr append c_str
data at first second make_pair make_tuple make_unique make_shared move forward swap sort stable_sort reverse
accumulate max_element min_element lower_bound upper_bound binary_search unique next_permutation fill iota
transform for_each count_if find_if all_of any_of none_of max min clamp gcd lcm to_string stoi stoll stod
numeric_limits priority_queue queue stack deque list multiset multimap bitset iostream fstream sstream
ifstream ofstream stringstream istringstream ostringstream setprecision fixed ios_base sync_with_stdio
nullptr_t uint64_t int64_t size_t include define ifdef ifndef endif pragma once""".split()


# language -> (keywords, types, library names)
WORDS = {"c": (C_KEYWORDS, TYPES, LIBRARY_NAMES), "cpp": (CPP_KEYWORDS, TYPES, LIBRARY_NAMES),
         "d": (D_KEYWORDS, D_TYPES, D_LIBRARY_NAMES)}


class CodeHighlighter(QSyntaxHighlighter):
    """Colours keywords, types, numbers, strings, comments and #lines in C, C++ and D.

    The block state says how a line ends, so the next one starts right: 0 in code, 1 inside a
    /* comment */, 2 inside a `raw string` of D, 10 + n inside n nested /+ comments +/ of D."""

    IN_COMMENT, IN_RAW, NESTED = 1, 2, 10

    def __init__(self, document: QTextDocument, language: str = "cpp"):
        super().__init__(document)
        self.language = language
        self.formats: dict[str, QTextCharFormat] = {}
        self._rules: list[tuple[QRegularExpression, str]] = []
        self._build_rules()
        self.restyle()

    def set_language(self, language: str) -> None:
        if language != self.language:
            self.language = language
            self._build_rules()
            self.rehighlight()

    def _build_rules(self) -> None:
        words, types, _ = WORDS[self.language]
        kw = QRegularExpression(r"\b(" + "|".join(sorted(set(words))) + r")\b")
        ty = QRegularExpression(r"\b(" + "|".join(types) + r")\b")
        mark = "_" if self.language == "d" else "'"      # 1_000_000 in D, 1'000'000 in C++ and C23
        self._rules = [
            (QRegularExpression(r"\b[A-Za-z_]\w*(?=\s*\()"), "function"),
            (ty, "type"),
            (kw, "keyword"),
            (QRegularExpression(rf"\b(0[xX][0-9A-Fa-f{mark}]+|0[bB][01{mark}]+|\d[\d{mark}]*(\.\d*)?([eE][+-]?\d+)?)"
                                r"[uUlLfF]*\b"), "number"),
        ]

    def restyle(self) -> None:
        colors = SYNTAX["dark" if ui.DARK else "light"]
        for key in ("keyword", "type", "string", "number", "comment", "preproc", "function"):
            f = QTextCharFormat()
            f.setForeground(QColor(colors[key]))
            if key == "keyword":
                f.setFontWeight(QFont.Weight.DemiBold)
            if key == "comment":
                f.setFontItalic(True)
            self.formats[key] = f
        self.rehighlight()

    def highlightBlock(self, text: str) -> None:  # noqa: N802 (Qt name)
        stripped = text.lstrip()
        if stripped.startswith("#"):
            self.setFormat(0, len(text), self.formats["preproc"])
            m = re.search(r"<[^>]*>|\"[^\"]*\"", text)
            if m:
                self.setFormat(m.start(), m.end() - m.start(), self.formats["string"])
        else:
            for rx, key in self._rules:
                it = rx.globalMatch(text)
                while it.hasNext():
                    m = it.next()
                    self.setFormat(m.capturedStart(), m.capturedLength(), self.formats[key])
        # strings, chars and comments last: they win over everything above
        self.setCurrentBlockState(0)
        i, n = 0, len(text)
        is_d, before = self.language == "d", self.previousBlockState()
        if is_d and before >= self.NESTED:
            i = self._nested(text, 0, before - self.NESTED)
        elif is_d and before == self.IN_RAW:
            i = self._raw(text, 0, 0)
        if before == self.IN_COMMENT:
            end = text.find("*/")
            if end < 0:
                self.setFormat(0, n, self.formats["comment"])
                self.setCurrentBlockState(1)
                return
            self.setFormat(0, end + 2, self.formats["comment"])
            i = end + 2
        while i < n:
            c = text[i]
            if is_d and c == "`":
                i = self._raw(text, i, i + 1)
            elif is_d and text.startswith("/+", i):
                i = self._nested(text, i, 0)
            elif c in "\"'":
                j = i + 1
                while j < n and text[j] != c:
                    j += 2 if text[j] == "\\" else 1
                self.setFormat(i, min(j + 1, n) - i, self.formats["string"])
                i = j + 1
            elif text.startswith("//", i):
                self.setFormat(i, n - i, self.formats["comment"])
                return
            elif text.startswith("/*", i):
                end = text.find("*/", i + 2)
                if end < 0:
                    self.setFormat(i, n - i, self.formats["comment"])
                    self.setCurrentBlockState(1)
                    return
                self.setFormat(i, end + 2 - i, self.formats["comment"])
                i = end + 2
            else:
                i += 1

    def _raw(self, text: str, start: int, search: int) -> int:
        """Colour D's `raw string` from `start`; returns where the code goes on."""
        end = text.find("`", search)
        stop = len(text) if end < 0 else end + 1
        self.setFormat(start, stop - start, self.formats["string"])
        if end < 0:
            self.setCurrentBlockState(self.IN_RAW)
        return stop

    def _nested(self, text: str, start: int, depth: int) -> int:
        """Colour D's /+ comment, which may hold others +/, from `start`."""
        i = start
        while i < len(text):
            two = text[i:i + 2]
            if two in ("/+", "+/"):
                depth += 1 if two == "/+" else -1
                i += 2
                if depth == 0:
                    break
            else:
                i += 1
        self.setFormat(start, i - start, self.formats["comment"])
        if depth:
            self.setCurrentBlockState(self.NESTED + depth)
        return i


# ------------------------------------------------------------------ editor
class _Gutter(QWidget):
    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.editor.gutter_width(), 0)

    def paintEvent(self, event) -> None:  # noqa: N802
        self.editor.paint_gutter(event)


class SignatureHelp(QFrame):
    """VS Code's parameter hints: a card just above the cursor showing the function being
    called, with the parameter being typed highlighted, and one line saying what it does.
    A child of the editor, so it never takes the focus: typing goes on underneath."""

    def __init__(self, editor: "CodeEditor"):
        super().__init__(editor)
        self.setObjectName("sighelp")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(2)
        self.text = QLabel()
        self.text.setTextFormat(Qt.TextFormat.RichText)
        self.text.setFont(ui.mono_font(10))
        self.doc = QLabel()
        self.doc.setTextFormat(Qt.TextFormat.RichText)
        self.doc.setWordWrap(True)
        lay.addWidget(self.text)
        lay.addWidget(self.doc)
        self.signature: signatures.Signature | None = None
        self.active: int | None = None
        self.hide()

    def show_for(self, sigs: list[signatures.Signature], choice: int, arg: int) -> None:
        import html
        sig = sigs[choice]
        self.signature = sig
        self.active = sig.param_for(arg)
        parts = []
        for i, param in enumerate(sig.params):
            esc = html.escape(param)
            parts.append(f"<b><span style='color:{ui.ACCENT}'>{esc}</span></b>" if i == self.active else esc)
        ret = f"<span style='color:{ui.MUTED}'>{html.escape(sig.returns)}</span> " if sig.returns else ""
        self.text.setText(f"{ret}{html.escape(sig.name)}(" + ", ".join(parts) + ")")
        notes = []
        if sig.doc:
            notes.append(html.escape(sig.doc))
        if sig.line:
            notes.append(f"defined on line {sig.line}")
        if len(sigs) > 1:
            notes.append(f"{choice + 1} of {len(sigs)}")
        self.doc.setText(f"<span style='color:{ui.MUTED}'>" + "  ·  ".join(notes) + "</span>")
        self.doc.setVisible(bool(notes))
        self.doc.setMaximumWidth(560)
        self.adjustSize()
        self.show()
        self.raise_()


class CodeEditor(QPlainTextEdit):
    """A QPlainTextEdit that knows a little C, C++ and D: auto-indent, Tab = 4 spaces, Ctrl+/ comments,
    closing brackets, and red / orange underlines on the lines the compiler complained about."""

    save_requested = Signal()

    PAIRS = {"(": ")", "[": "]", "{": "}"}

    def __init__(self):
        super().__init__()
        self.setObjectName("editor")
        self.setFont(ui.mono_font(11))
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.diagnostics: list[codetools.Diagnostic] = []
        self._by_line: dict[int, codetools.Diagnostic] = {}
        self.gutter = _Gutter(self)
        self.highlighter = CodeHighlighter(self.document())
        self.blockCountChanged.connect(self._update_margins)
        self.updateRequest.connect(self._update_gutter)
        self.cursorPositionChanged.connect(self._refresh_selections)
        self.textChanged.connect(self._drop_stale_marks)
        self._update_margins()
        ui.theme_events.changed.connect(self._restyle)
        self.setMouseTracking(True)
        self._complete_on = True
        self._completer: QCompleter | None = None
        self._words_rev = -1
        self._words: list[str] = []
        self._hints_on = True
        self._sigs_rev = -1
        self._file_sigs: list[signatures.Signature] = []
        self.sig_help = SignatureHelp(self)
        self.cursorPositionChanged.connect(self._cursor_moved_for_hints)
        # Matching bracket and other uses of the word under the cursor: worked out a moment
        # after the cursor stops, so holding an arrow key or typing fast costs nothing.
        self._marks: list[tuple[int, int, str]] = []       # (start, end, "bracket" | "word")
        self._marks_timer = QTimer(self)
        self._marks_timer.setSingleShot(True)
        self._marks_timer.setInterval(120)
        self._marks_timer.timeout.connect(self._find_marks)
        self.cursorPositionChanged.connect(self._marks_soon)

    # ---------------------------------------------------------------- look
    def _restyle(self) -> None:
        self.highlighter.restyle()
        self._refresh_selections()
        self.gutter.update()

    def gutter_width(self) -> int:
        digits = len(str(max(1, self.blockCount())))
        return 22 + self.fontMetrics().horizontalAdvance("9") * max(3, digits)

    def _update_margins(self, *_) -> None:
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)

    def _update_gutter(self, rect, dy) -> None:
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.gutter.setGeometry(QRect(cr.left(), cr.top(), self.gutter_width(), cr.height()))

    def paint_gutter(self, event) -> None:
        colors = SYNTAX["dark" if ui.DARK else "light"]
        painter = QPainter(self.gutter)
        painter.fillRect(event.rect(), QColor(ui.CONSOLE or "#161618"))
        block = self.firstVisibleBlock()
        number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        current = self.textCursor().blockNumber()
        h = self.fontMetrics().height()
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                d = self._by_line.get(number + 1)
                if d:
                    painter.setBrush(QColor(ui.ERR if d.severity == "error" else ui.WARN))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawEllipse(5, top + h // 2 - 3, 7, 7)
                painter.setPen(QColor(ui.TEXT if number == current else colors["gutter"]))
                painter.drawText(0, top, self.gutter.width() - 8, h, Qt.AlignmentFlag.AlignRight, str(number + 1))
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            number += 1

    def _refresh_selections(self) -> None:
        colors = SYNTAX["dark" if ui.DARK else "light"]
        sels = []
        line = QTextEdit.ExtraSelection()
        line.format.setBackground(QColor(colors["current"]))
        line.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        line.cursor = self.textCursor()
        line.cursor.clearSelection()
        sels.append(line)
        doc = self.document()
        if self._marks:
            word_bg = QColor(ui._mix(ui.CONSOLE or "#161618", ui.ACCENT or "#0a84ff", 0.2))
            bracket_bg = QColor(ui._mix(ui.CONSOLE or "#161618", ui.ACCENT or "#0a84ff", 0.35))
            for start, end, kind in self._marks:
                sel = QTextEdit.ExtraSelection()
                sel.format.setBackground(bracket_bg if kind == "bracket" else word_bg)
                if kind == "bracket":
                    sel.format.setFontWeight(QFont.Weight.Bold)
                cur = QTextCursor(doc)
                cur.setPosition(min(start, doc.characterCount() - 1))
                cur.setPosition(min(end, doc.characterCount() - 1), QTextCursor.MoveMode.KeepAnchor)
                sel.cursor = cur
                sels.append(sel)
        for d in self.diagnostics:
            block = doc.findBlockByNumber(d.line - 1)
            if not block.isValid():
                continue
            sel = QTextEdit.ExtraSelection()
            sel.format.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
            sel.format.setUnderlineColor(QColor(ui.ERR if d.severity == "error" else ui.WARN))
            cur = QTextCursor(block)
            text = block.text()
            start = len(text) - len(text.lstrip())
            if d.column > 0 and d.column - 1 < len(text):
                start = d.column - 1
            cur.setPosition(block.position() + start)
            cur.setPosition(block.position() + max(len(text.rstrip()), start + 1), QTextCursor.MoveMode.KeepAnchor)
            sel.cursor = cur
            sels.append(sel)
        self.setExtraSelections(sels)

    # ------------------------------------------------- bracket and word marks
    def _marks_soon(self) -> None:
        if self._marks:                       # old marks go at once, new ones come after the pause
            self._marks = []
        self._marks_timer.start()

    def _find_marks(self) -> None:
        """Highlight the bracket next to the cursor with its partner, and every other use of
        the name under the cursor (whole words, at most 300, files under 400 KB)."""
        marks: list[tuple[int, int, str]] = []
        cur = self.textCursor()
        doc = self.document()
        if doc.characterCount() < 400_000 and not cur.hasSelection():
            text = self.toPlainText()
            pair = codetools.matching_bracket(text, cur.position())
            if pair:
                marks += [(pair[0], pair[0] + 1, "bracket"), (pair[1], pair[1] + 1, "bracket")]
            span = codetools.word_at(cur.block().text(), cur.positionInBlock())
            if span:
                word = cur.block().text()[span[0]:span[1]]
                if word:
                    hits = [m.start() for m in re.finditer(r"(?<![\w])" + re.escape(word) + r"(?![\w])", text)]
                    if 1 < len(hits) <= 300:
                        marks += [(h, h + len(word), "word") for h in hits]
        self._marks = marks
        self._refresh_selections()

    def marked_words(self) -> int:
        return sum(1 for m in self._marks if m[2] == "word")

    # ------------------------------------------------------------ moving lines
    def move_lines(self, delta: int, copy: bool = False) -> bool:
        """Alt+Up / Alt+Down: move the current line or the selected lines.
        Shift+Alt+Up / Down: duplicate them. One Ctrl+Z undoes it."""
        first, last = self._selected_blocks()
        doc = self.document()
        lines = [doc.findBlockByNumber(i).text() for i in range(doc.blockCount())]
        col = self.textCursor().positionInBlock()
        got = (codetools.duplicate_lines(lines, first, last, delta) if copy
               else codetools.move_lines(lines, first, last, delta))
        if not got:
            return False
        new, nf, nl = got
        if copy:                                   # old lines first..last become the block twice
            old_lo, old_hi, new_lo, new_hi = first, last, first, last + (last - first + 1)
        else:                                      # the block and the line it jumps over
            old_lo, old_hi = min(first, nf), max(last, nl)
            new_lo, new_hi = old_lo, old_hi
        start_b, end_b = doc.findBlockByNumber(old_lo), doc.findBlockByNumber(old_hi)
        cur = QTextCursor(doc)
        cur.beginEditBlock()
        cur.setPosition(start_b.position())
        cur.setPosition(end_b.position() + len(end_b.text()), QTextCursor.MoveMode.KeepAnchor)
        cur.insertText("\n".join(new[new_lo:new_hi + 1]))
        cur.endEditBlock()
        a, b = doc.findBlockByNumber(nf), doc.findBlockByNumber(nl)
        sel = QTextCursor(doc)
        if nf == nl and not self.textCursor().hasSelection():
            sel.setPosition(a.position() + min(col, len(a.text())))
        else:
            sel.setPosition(a.position())
            sel.setPosition(b.position() + len(b.text()), QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(sel)
        return True

    # -------------------------------------------------------- diagnostics
    def set_diagnostics(self, diags: list[codetools.Diagnostic]) -> None:
        self.diagnostics = [d for d in diags if d.severity in ("error", "warning")]
        self._by_line = {d.line: d for d in self.diagnostics}
        self._marked_text = self.toPlainText()
        self._refresh_selections()
        self.gutter.update()

    def _drop_stale_marks(self) -> None:
        """Underlines belong to the text that was compiled: once the user edits it, they go
        (a line number may no longer point at the same code). The next build brings them back."""
        if self.diagnostics and self.toPlainText() != getattr(self, "_marked_text", None):
            self.diagnostics, self._by_line = [], {}
            self._refresh_selections()
            self.gutter.update()

    def event(self, ev) -> bool:
        if ev.type() == ev.Type.ToolTip and self._by_line:
            cur = self.cursorForPosition(ev.pos() - self.viewport().pos())
            d = self._by_line.get(cur.blockNumber() + 1)
            if d:
                QToolTip.showText(ev.globalPos(), f"{d.severity}: {d.message}", self)
                return True
            QToolTip.hideText()
        return super().event(ev)

    # ------------------------------------------------------------ editing
    def go_to(self, line: int, column: int = 0, focus: bool = True) -> None:
        block = self.document().findBlockByNumber(max(0, line - 1))
        if not block.isValid():
            return
        cur = QTextCursor(block)
        if column > 1:
            cur.setPosition(block.position() + min(column - 1, len(block.text())))
        self.setTextCursor(cur)
        self.centerCursor()
        if focus:
            self.setFocus()

    def _selected_blocks(self) -> tuple[int, int]:
        cur = self.textCursor()
        doc = self.document()
        first = doc.findBlock(cur.selectionStart()).blockNumber()
        last_block = doc.findBlock(cur.selectionEnd())
        last = last_block.blockNumber()
        if cur.hasSelection() and cur.selectionEnd() == last_block.position() and last > first:
            last -= 1                               # selection ends at the start of a line: not that line
        return first, last

    def _replace_lines(self, first: int, last: int, new_lines: list[str]) -> None:
        doc = self.document()
        start = doc.findBlockByNumber(first)
        end = doc.findBlockByNumber(last)
        cur = QTextCursor(start)
        cur.beginEditBlock()
        cur.setPosition(start.position())
        cur.setPosition(end.position() + len(end.text()), QTextCursor.MoveMode.KeepAnchor)
        cur.insertText("\n".join(new_lines))
        cur.endEditBlock()
        sel = QTextCursor(doc.findBlockByNumber(first))
        last_b = doc.findBlockByNumber(first + len(new_lines) - 1)
        sel.setPosition(last_b.position() + len(last_b.text()), QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(sel)

    def toggle_comment(self) -> None:
        first, last = self._selected_blocks()
        doc = self.document()
        lines = [doc.findBlockByNumber(i).text() for i in range(first, last + 1)]
        self._replace_lines(first, last, codetools.toggle_comment(lines))

    def _indent(self, dedent: bool) -> None:
        first, last = self._selected_blocks()
        doc = self.document()
        out = []
        for i in range(first, last + 1):
            t = doc.findBlockByNumber(i).text()
            if dedent:
                pre = codetools.leading(t).expandtabs(4)
                cut = min(len(pre), 4)
                out.append(t.expandtabs(4)[cut:] if t.startswith((" ", "\t")) else t)
            else:
                out.append(codetools.INDENT + t if t.strip() else t)
        self._replace_lines(first, last, out)

    # --------------------------------------------------------- completion
    def set_autocomplete(self, on: bool) -> None:
        """Suggestions while typing (Ctrl+Space still asks when this is off)."""
        self._complete_on = bool(on)
        if not on and self._completer:
            self._completer.popup().hide()

    def completer(self) -> QCompleter:
        if self._completer is None:
            c = QCompleter(self)
            c.setWidget(self)
            c.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            c.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            c.setModelSorting(QCompleter.ModelSorting.UnsortedModel)          # our order: the file's names first
            c.setMaxVisibleItems(9)
            c.setModel(QStringListModel(c))
            c.popup().setObjectName("completer")
            c.popup().setFont(self.font())
            c.activated.connect(self.insert_completion)
            self._completer = c
        return self._completer

    def word_list(self) -> list[str]:
        """Keywords, library names and every name already in the file, read again only after
        the text changed (document revision), and only for files under 400 KB."""
        rev = self.document().revision()
        if rev != self._words_rev:
            builtin = set().union(*WORDS[self.highlighter.language])
            words: set[str] = set()
            if self.document().characterCount() < 400_000:
                # Every name in the file except the one being typed (it would suggest itself).
                text, pos = self.toPlainText(), self.textCursor().position()
                start = pos
                while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
                    start -= 1
                end = pos
                while end < len(text) and (text[end].isalnum() or text[end] == "_"):
                    end += 1
                words.update(re.findall(r"\b[A-Za-z_]\w{2,}\b", text[:start] + " " + text[end:]))
            # The file's own names first (what you most likely mean), then the language and library.
            self._words = sorted(words, key=str.lower) + sorted(builtin - words, key=str.lower)
            self._words_rev = rev
        return self._words

    def prefix(self) -> str:
        cur = self.textCursor()
        m = re.search(r"[A-Za-z_]\w*$", cur.block().text()[: cur.positionInBlock()])
        return m.group(0) if m else ""

    def _in_code(self) -> bool:
        """False inside a // comment or an unfinished string on the current line."""
        cur = self.textCursor()
        before = cur.block().text()[: cur.positionInBlock()]
        if len(codetools.strip_line_comment(before)) != len(before):
            return False
        quotes = len(re.findall(r'(?<!\\)"', before))
        return quotes % 2 == 0

    def show_completions(self, forced: bool = False) -> bool:
        """Open (or update) the list for the word before the cursor. True if it is shown."""
        c = self.completer()
        prefix = self.prefix()
        if not forced and (len(prefix) < 3 or not self._in_code()):
            c.popup().hide()
            return False
        words = self.word_list()
        model = c.model()
        if model.stringList() is not words:
            model.setStringList(words)
        c.setCompletionPrefix(prefix)
        n = c.completionCount()
        if n == 0 or (n == 1 and c.currentCompletion() == prefix):
            c.popup().hide()
            return False
        c.popup().setCurrentIndex(c.completionModel().index(0, 0))
        rect = self.cursorRect()
        rect.translate(self.viewportMargins().left(), 4)
        rect.setWidth(max(220, c.popup().sizeHintForColumn(0) + c.popup().verticalScrollBar().sizeHint().width() + 30))
        c.complete(rect)
        return True

    def insert_completion(self, word: str) -> None:
        cur = self.textCursor()
        prefix = self.prefix()
        cur.beginEditBlock()
        cur.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.KeepAnchor, len(prefix))
        cur.insertText(word)
        cur.endEditBlock()
        self.setTextCursor(cur)
        if self._completer:
            self._completer.popup().hide()

    # ----------------------------------------------------- parameter hints
    def set_param_hints(self, on: bool) -> None:
        """Parameter hints while typing a call (Ctrl+Shift+Space still shows them when off)."""
        self._hints_on = bool(on)
        if not on:
            self.sig_help.hide()

    def file_signatures(self) -> list[signatures.Signature]:
        """The file's own functions, read again only after the text changed."""
        rev = self.document().revision()
        if rev != self._sigs_rev:
            big = self.document().characterCount() > 400_000
            self._file_sigs = [] if big else signatures.file_functions(self.toPlainText(),
                                                                              self.highlighter.language)
            self._sigs_rev = rev
        return self._file_sigs

    def update_signature_help(self) -> bool:
        """Show, move or hide the hint for the call around the cursor. True if shown."""
        cur = QTextCursor(self.textCursor())
        pos = cur.position()
        cur.setPosition(max(0, pos - 4000))
        cur.setPosition(pos, QTextCursor.MoveMode.KeepAnchor)
        before = cur.selectedText().replace("\u2029", "\n")
        call = signatures.call_at(before)
        sigs = signatures.signatures_for(call[0], self.file_signatures(), self.highlighter.language) if call else []
        if not sigs:
            self.sig_help.hide()
            return False
        self.sig_help.show_for(sigs, signatures.best_overload(sigs, call[1]), call[1])
        rect = self.cursorRect()
        top_left = self.viewport().mapTo(self, rect.topLeft())
        x = max(4, min(top_left.x() - 12, self.width() - self.sig_help.width() - 8))
        y = top_left.y() - self.sig_help.height() - 4
        if y < 2:                                  # no room above the first line: show it below
            y = top_left.y() + rect.height() + 4
        self.sig_help.move(x, y)
        return True

    def _cursor_moved_for_hints(self) -> None:
        if self.sig_help.isVisible():
            QTimer.singleShot(0, self.update_signature_help)

    def _popup_key(self, e) -> bool:
        """Keys the open suggestion list takes: Enter / Tab accept, Esc closes."""
        if not self._completer or not self._completer.popup().isVisible():
            if e.key() == Qt.Key.Key_Escape and self.sig_help.isVisible():
                self.sig_help.hide()
                return True
            return False
        key = e.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            idx = self._completer.popup().currentIndex()
            word = idx.data() if idx.isValid() else self._completer.currentCompletion()
            if word:
                self.insert_completion(word)
            return True
        if key == Qt.Key.Key_Escape:
            self._completer.popup().hide()
            return True
        return False

    def keyPressEvent(self, e) -> None:  # noqa: N802
        if self._popup_key(e):
            return
        ctrl = bool(e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier))
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if ctrl and e.key() == Qt.Key.Key_Space:
            if shift:
                self.update_signature_help()
            else:
                self.show_completions(forced=True)
            return
        self._key(e)
        text = e.text()
        if text in ("(", ",", ")") and (self._hints_on or self.sig_help.isVisible()):
            self.update_signature_help()
        popup = self._completer.popup() if self._completer else None
        if text and (text.isalnum() or text == "_") and not ctrl:
            if self._complete_on or (popup and popup.isVisible()):
                self.show_completions()
        elif e.key() == Qt.Key.Key_Backspace and popup and popup.isVisible():
            self.show_completions()
        elif popup and popup.isVisible() and e.key() not in (Qt.Key.Key_Shift, Qt.Key.Key_Control):
            popup.hide()

    def _key(self, e) -> None:
        key, mods, text = e.key(), e.modifiers(), e.text()
        cur = self.textCursor()
        ctrl = bool(mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier))
        if ctrl and key == Qt.Key.Key_Slash:
            self.toggle_comment()
            return
        alt = bool(mods & Qt.KeyboardModifier.AltModifier)
        if alt and not ctrl and key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.move_lines(-1 if key == Qt.Key.Key_Up else 1,
                            copy=bool(mods & Qt.KeyboardModifier.ShiftModifier))
            return
        if key == Qt.Key.Key_Tab and not ctrl:
            if cur.hasSelection() and " " in cur.selectedText():
                self._indent(False)
            else:
                col = cur.positionInBlock()
                cur.insertText(" " * (4 - col % 4))
            return
        if key == Qt.Key.Key_Backtab:
            self._indent(True)
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not ctrl:
            before = cur.block().text()[: cur.positionInBlock()]
            after = cur.block().text()[cur.positionInBlock():]
            indent = codetools.indent_after(before)
            cur.beginEditBlock()
            cur.insertText("\n" + indent)
            if before.rstrip().endswith("{") and after.strip().startswith("}"):
                # between { and }: the } goes on its own line, one level back
                pos = cur.position()
                cur.insertText("\n" + codetools.leading(before))
                cur.setPosition(pos)
            cur.endEditBlock()
            self.setTextCursor(cur)
            return
        if text == "}":
            line = cur.block().text()[: cur.positionInBlock()]
            new = codetools.dedent_for_closer(line)
            if new is not None and not cur.hasSelection():
                cur.beginEditBlock()
                cur.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
                cur.insertText(new + "}")
                cur.endEditBlock()
                return
        nxt = cur.block().text()[cur.positionInBlock(): cur.positionInBlock() + 1]
        if text and text in self.PAIRS.values() and nxt == text and not cur.hasSelection():
            cur.movePosition(QTextCursor.MoveOperation.Right)          # type over the closer
            self.setTextCursor(cur)
            return
        if text in self.PAIRS and not cur.hasSelection() and (not nxt or nxt in " \t)];,"):
            cur.insertText(text + self.PAIRS[text])
            cur.movePosition(QTextCursor.MoveOperation.Left)
            self.setTextCursor(cur)
            return
        if key == Qt.Key.Key_Backspace and not cur.hasSelection():
            pos = cur.positionInBlock()
            t = cur.block().text()
            if 0 < pos < len(t) and self.PAIRS.get(t[pos - 1]) == t[pos]:
                cur.deleteChar()                    # ( | )  : delete both
        super().keyPressEvent(e)


# --------------------------------------------------------------- the panel
def replace_file(tmp: Path, target: Path, attempts: int = 20, pause: float = 0.05) -> None:
    """tmp.replace(target), tried again for about a second: Windows refuses it while
    another program (an antivirus, an indexer) has the target open."""
    for attempt in range(attempts):
        try:
            tmp.replace(target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise                              # still locked: let save() report it
            time.sleep(pause)


class EditorPanel(QFrame):
    """The editor card: file name, unsaved dot, Find bar, and the file kept in sync with the disk.

    Signals: saved(Path) after every save; changed_on_disk(Path) when another program
    (VS Code...) rewrote the file and the editor had no unsaved changes (it reloads itself)."""

    saved = Signal(object)
    changed_on_disk = Signal(object)
    dirty_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.path: Path | None = None
        self._newline = "\n"
        self._disk_text = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 8, 8)
        lay.setSpacing(4)

        self.title = ui.label("EDITOR", "caps")
        self.dot = ui.label("", "muted")
        self.b_save = ui.button("Save", self.save, flat=True)
        self.b_save.setToolTip("Save (Ctrl+S). F5 saves for you before building.")
        self.b_find = ui.button("Find", self.show_find, flat=True)
        self.b_find.setToolTip("Find in the file (Ctrl+F). Go to a line: Ctrl+G.")
        self.b_vscode = ui.button("VS Code", None, flat=True)
        self.b_vscode.setToolTip("Open this file in VS Code, at the cursor's line")
        lay.addWidget(ui.row(self.title, self.dot, "stretch", self.b_find, self.b_save, self.b_vscode,
                             stretch_end=False))

        self.find_bar = QWidget()
        fv = QVBoxLayout(self.find_bar)
        fv.setContentsMargins(0, 0, 0, 2)
        fv.setSpacing(4)
        fl = QHBoxLayout()
        fl.setSpacing(6)
        self.find_field = QLineEdit()
        self.find_field.setPlaceholderText("Find  (Enter: next, Shift+Enter: previous, Esc: close)")
        self.find_field.returnPressed.connect(lambda: self.find_next(False))
        self.find_count = ui.label("", "faint")
        self.b_case = self._toggle("Aa", "Match case")
        self.b_word = self._toggle("W", "Whole words only")
        self.b_more = self._toggle("Replace", "Show Replace (Ctrl+H, Option+Cmd+F on a Mac)")
        self.b_more.toggled.connect(self._show_replace_row)
        fl.addWidget(self.find_field, 1)
        fl.addWidget(self.find_count)
        fl.addWidget(self.b_case)
        fl.addWidget(self.b_word)
        fl.addWidget(ui.button("‹", lambda: self.find_next(True), flat=True))
        fl.addWidget(ui.button("›", lambda: self.find_next(False), flat=True))
        fl.addWidget(self.b_more)
        fl.addWidget(ui.button("Done", self.hide_find, flat=True))
        fv.addLayout(fl)
        self.replace_row = QWidget()
        rl = QHBoxLayout(self.replace_row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        self.replace_field = QLineEdit()
        self.replace_field.setPlaceholderText("Replace with  (Enter: replace and find the next)")
        self.replace_field.returnPressed.connect(self.replace_one)
        rl.addWidget(self.replace_field, 1)
        rl.addWidget(ui.button("Replace", self.replace_one, flat=True))
        rl.addWidget(ui.button("All", self.replace_all, flat=True))
        self.replace_row.hide()
        fv.addWidget(self.replace_row)
        self.find_bar.hide()
        self.find_field.textChanged.connect(self._count_matches)
        self.b_case.toggled.connect(lambda *_: self._count_matches(self.find_field.text()))
        self.b_word.toggled.connect(lambda *_: self._count_matches(self.find_field.text()))
        lay.addWidget(self.find_bar)

        self.editor = CodeEditor()
        self.editor.setPlaceholderText("Open a file (Ctrl+O) or create one (Ctrl+N) to edit it here.")
        self.editor.setReadOnly(True)
        lay.addWidget(self.editor, 1)
        self.editor.document().modificationChanged.connect(self._on_modified)
        self.status_line = ui.label("", "statusline")
        lay.addWidget(self.status_line)
        self.editor.cursorPositionChanged.connect(self._show_status)
        self.editor.selectionChanged.connect(self._show_status)

        QShortcut(QKeySequence("Escape"), self.find_bar, self.hide_find,
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence("Shift+Return"), self.find_field, lambda: self.find_next(True),
                  context=Qt.ShortcutContext.WidgetShortcut)

        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(self._file_changed)
        self._disk_timer = QTimer(self)              # editors save in several steps: wait for the last
        self._disk_timer.setSingleShot(True)
        self._disk_timer.setInterval(250)
        self._disk_timer.timeout.connect(self._check_disk)

    # ---------------------------------------------------------------- state
    @property
    def dirty(self) -> bool:
        return self.path is not None and self.editor.document().isModified()

    def _on_modified(self, modified: bool) -> None:
        self.dot.setText("●  unsaved" if modified else "")
        self.dirty_changed.emit(modified)

    def _show_title(self) -> None:
        self.title.setText(self.path.name.upper() if self.path else "EDITOR")

    # ----------------------------------------------------------- load/save
    def load(self, path: Path) -> bool:
        """Show `path`. False (and the editor left empty, read-only) if it cannot be shown."""
        path = Path(path)
        if self.path and str(self.path) in self.watcher.files():
            self.watcher.removePath(str(self.path))
        self.path = None
        self.editor.set_diagnostics([])
        self.editor.sig_help.hide()
        try:
            size = path.stat().st_size
            if size > MAX_BYTES:
                raise ValueError(f"{path.name} is {size // 1_000_000} MB: open it in VS Code")
            raw = path.read_bytes()
            text = raw.decode("utf-8", errors="replace")
        except (OSError, ValueError) as exc:
            self.editor.setPlainText("")
            self.editor.setPlaceholderText(f"Cannot show this file here: {exc}")
            self.editor.setReadOnly(True)
            self._show_title()
            return False
        self._newline = "\r\n" if b"\r\n" in raw else "\n"
        text = text.replace("\r\n", "\n")
        self._disk_text = text
        suffix = path.suffix.lower()
        self.editor.highlighter.set_language(next(
            (key for key, lang in languages.LANGUAGES.items() if suffix in lang.extensions + lang.headers), "cpp"))
        self.editor.setPlainText(text)
        self.editor.document().setModified(False)
        self.editor.setReadOnly(False)
        self.path = path
        self._show_title()
        self._show_status()
        self.watcher.addPath(str(path))
        return True

    def save(self) -> bool:
        """Write the editor to disk if there is something to write. True when the file on
        disk now holds what the editor shows."""
        if not self.path:
            return False
        if not self.dirty:
            return True
        text = self.editor.toPlainText()
        if text and not text.endswith("\n"):
            text += "\n"                           # GCC warns about a missing final newline in C
        try:
            data = text.replace("\n", self._newline).encode("utf-8")
            tmp = self.path.with_name(self.path.name + ".devkit-tmp")
            tmp.write_bytes(data)
            replace_file(tmp, self.path)           # never a half-written file
        except OSError as exc:
            QToolTip.showText(self.b_save.mapToGlobal(self.b_save.rect().bottomLeft()), f"Not saved: {exc}")
            return False
        self._disk_text = text
        self.editor.document().setModified(False)
        if str(self.path) not in self.watcher.files():
            self.watcher.addPath(str(self.path))   # replace() made a new file: watch it again
        self.saved.emit(self.path)
        return True

    def _file_changed(self, _name: str) -> None:
        self._disk_timer.start()

    def _check_disk(self) -> None:
        if not self.path:
            return
        if str(self.path) not in self.watcher.files() and self.path.exists():
            self.watcher.addPath(str(self.path))
        try:
            text = self.path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n")
        except OSError:
            return
        if text == self._disk_text:
            return                                  # our own save, or a touch
        self._disk_text = text
        if self.dirty:
            self.dot.setText("●  unsaved, and changed on disk: saving will replace the disk version")
            return
        self.reload_keep_position(text)
        self.changed_on_disk.emit(self.path)

    def reload_keep_position(self, text: str) -> None:
        cur = self.editor.textCursor()
        line, col = cur.blockNumber(), cur.positionInBlock()
        bar = self.editor.verticalScrollBar().value()
        self.editor.setPlainText(text)
        self.editor.document().setModified(False)
        self.editor.go_to(line + 1, col + 1)
        self.editor.verticalScrollBar().setValue(bar)

    # ---------------------------------------------------------------- find
    @staticmethod
    def _toggle(text: str, tip: str):
        b = ui.button(text)
        b.setProperty("toggle", True)
        b.setCheckable(True)
        b.setToolTip(tip)
        return b

    def show_find(self) -> None:
        self.find_bar.show()
        sel = self.editor.textCursor().selectedText()
        if sel and "\u2029" not in sel and len(sel) < 200:
            self.find_field.setText(sel)
        self.find_field.setFocus()
        self.find_field.selectAll()

    def show_replace(self) -> None:
        self.show_find()
        self.b_more.setChecked(True)
        if self.find_field.text():
            self.replace_field.setFocus()
            self.replace_field.selectAll()

    def _show_replace_row(self, on: bool) -> None:
        self.replace_row.setVisible(on)

    def hide_find(self) -> None:
        self.find_bar.hide()
        self.editor.setFocus()

    def _flags(self) -> QTextDocument.FindFlag:
        flags = QTextDocument.FindFlag(0)
        if self.b_case.isChecked():
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if self.b_word.isChecked():
            flags |= QTextDocument.FindFlag.FindWholeWords
        return flags

    def _pattern(self, text: str) -> re.Pattern:
        body = re.escape(text)
        if self.b_word.isChecked():
            body = r"(?<!\w)" + body + r"(?!\w)"
        return re.compile(body, 0 if self.b_case.isChecked() else re.IGNORECASE)

    def _count_matches(self, text: str) -> None:
        if not text:
            self.find_count.setText("")
            return
        n = len(self._pattern(text).findall(self.editor.toPlainText()))
        self.find_count.setText(f"{n} found" if n else "not found")

    def find_next(self, backwards: bool = False) -> bool:
        text = self.find_field.text()
        if not text:
            return False
        flags = self._flags()
        if backwards:
            flags |= QTextDocument.FindFlag.FindBackward
        if self.editor.find(text, flags):
            return True
        cur = self.editor.textCursor()             # wrap around
        cur.movePosition(QTextCursor.MoveOperation.End if backwards else QTextCursor.MoveOperation.Start)
        self.editor.setTextCursor(cur)
        return self.editor.find(text, flags)

    def _selection_matches(self) -> bool:
        sel = self.editor.textCursor().selectedText()
        return bool(sel) and self._pattern(self.find_field.text()).fullmatch(sel) is not None

    def replace_one(self) -> bool:
        """Replace the selected match (finding one first if needed), then go to the next."""
        if not self.find_field.text() or self.editor.isReadOnly():
            return False
        if not self._selection_matches() and not self.find_next(False):
            return False
        self.editor.textCursor().insertText(self.replace_field.text())
        self._count_matches(self.find_field.text())
        self.find_next(False)
        return True

    def replace_all(self) -> int:
        """Replace every match in one step (one Ctrl+Z undoes it). Returns how many."""
        text = self.find_field.text()
        if not text or self.editor.isReadOnly():
            return 0
        doc = self.editor.document()
        flags = self._flags()
        new = self.replace_field.text()
        cur = QTextCursor(doc)
        cur.beginEditBlock()
        found = doc.find(text, 0, flags)
        n = 0
        while not found.isNull():
            found.insertText(new)
            n += 1
            found = doc.find(text, found.position(), flags)
        cur.endEditBlock()
        self.find_count.setText(f"replaced {n}" if n else "not found")
        return n

    # ---------------------------------------------------------- status line
    def _show_status(self) -> None:
        if not self.path:
            self.status_line.setText("")
            return
        cur = self.editor.textCursor()
        parts = [f"Ln {cur.blockNumber() + 1}, Col {cur.positionInBlock() + 1}"]
        if cur.hasSelection():
            n = abs(cur.selectionEnd() - cur.selectionStart())
            parts.append(f"{n} selected")
        label = languages.LABELS[self.editor.highlighter.language]
        is_header = self.path.suffix.lower() in languages.HEADER_EXTENSIONS
        parts += [f"{label} header" if is_header else label,
                  "CRLF" if self._newline == "\r\n" else "LF", "Spaces: 4", "UTF-8"]
        self.status_line.setText("   ·   ".join(parts))

    def ask_line(self) -> None:
        n, ok = QInputDialog.getInt(self, "Go to line", f"Line (1 to {self.editor.blockCount()}):",
                                    self.editor.textCursor().blockNumber() + 1, 1, self.editor.blockCount())
        if ok:
            self.editor.go_to(n)
