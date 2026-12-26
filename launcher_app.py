"""C/C++ DevKit Launcher: pick a C, C++ or D file, choose the options, build and run it.

Run with launcher.bat (Windows), launcher.command (macOS), ./launcher.sh (Linux), or:
    python launcher_app.py [file or folder]
Shortcuts: Ctrl+O open a file, Ctrl+Shift+O open a folder, Ctrl+N new file from a template,
Ctrl+K search files and actions, Ctrl+B build, F5 run (saves and rebuilds if needed), Shift+F5 stop,
Ctrl+Shift+M mini card (a small window to keep beside VS Code; also: launcher_app.py --mini),
Ctrl+S save, Ctrl+F find, Ctrl+H replace, Ctrl+G go to line, Ctrl+R go to function, Ctrl+/ comment lines,
Ctrl+Space suggestions, Ctrl+Shift+Space parameter hints, Alt+Up/Down move lines.
"""

from __future__ import annotations

import codecs
import os
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QEvent, QFileSystemWatcher, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLineEdit, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
    QScrollArea, QSplitter, QTreeWidget, QTreeWidgetItem, QTreeWidgetItemIterator, QVBoxLayout, QWidget,
)

from devkit import codetools, hints, languages, project, system, templates, toolchain
from devkit.buildplan import Plan, compile_plan, plan_for, read_assembly, record_build
from devkit import qt as ui
from devkit.editor import EditorPanel
from devkit.minicard import MiniCard

# Ctrl+H on Windows and Linux; on macOS Qt turns Ctrl into Cmd, and Cmd+H hides the app, so Xcode's Option+Cmd+F.
REPLACE_KEY = "Ctrl+Alt+F" if system.IS_MAC else "Ctrl+H"
LANG_LABEL, LABEL_LANG = languages.LABELS, languages.BY_LABEL
PATH_ROLE = Qt.ItemDataRole.UserRole
IS_DIR_ROLE = Qt.ItemDataRole.UserRole + 1
KIND_TIPS = {
    **{key: f"{label} source" for key, label in LANG_LABEL.items()},
    "header": "Header: included by sources, not run on its own", "other": f"Not a {languages.names()} file",
}


class Explorer(QFrame):
    """The open folder as a tree, like VS Code's explorer.

    C, C++, D and header files get their own icon; a green dot marks the files that
    define main(), the ones F5 can build and run. The tree follows the disk: a
    watcher rescans when files are added, removed or renamed, and the window
    rescans when it comes back to the front, which catches edits made in VS Code.

    Scans run on a worker thread, so a big folder never freezes the window: the
    UI thread only swaps in the finished result. One scan runs at a time; a
    request made meanwhile is remembered and runs straight after."""

    POLL_MS = 25

    def __init__(self, window: "LauncherWindow"):
        super().__init__()
        self.window = window
        self.setObjectName("card")
        self.setFixedWidth(270)
        self.folder: Path | None = None
        self.scanner = project.Scanner()
        self.scan: project.Scan | None = None
        self._items: dict[str, QTreeWidgetItem] = {}
        self._gen = 0                                 # bumped on open/close: older scan results are dropped
        self.scanning = False
        self._again = False
        self._result = None
        self._result_lock = threading.Lock()
        self._callbacks: list = []
        self.last_scan = 0.0
        self._poll = QTimer(self)
        self._poll.setInterval(self.POLL_MS)
        self._poll.timeout.connect(self._collect)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 12, 8, 10)
        lay.setSpacing(6)
        self.b_refresh = ui.button("Refresh", self.refresh, flat=True)
        self.b_refresh.setToolTip("Scan the folder again")
        self.b_close = ui.button("Close", self.close_folder, flat=True)
        lay.addWidget(ui.row(ui.label("EXPLORER", "caps"), "stretch", self.b_refresh, self.b_close,
                             spacing=0, stretch_end=False))
        self.title = ui.label("No folder open", "heading", wrap=True)
        lay.addWidget(self.title)

        self.tree = QTreeWidget()
        self.tree.setObjectName("explorer")
        self.tree.setHeaderHidden(True)
        self.tree.setIconSize(QSize(18, 18))
        self.tree.setAttribute(Qt.WidgetAttribute.WA_MacShowFocusRect, False)
        self.tree.setIndentation(14)
        self.tree.setUniformRowHeights(True)
        ui.smooth_scroll(self.tree)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.currentItemChanged.connect(lambda item, _prev: self._chosen(item))   # click or arrow keys
        self.tree.itemActivated.connect(self._activated)
        self.tree.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self.tree, 1)

        self.empty = QWidget()
        empty_lay = QVBoxLayout(self.empty)
        empty_lay.setContentsMargins(0, 8, 0, 0)
        empty_lay.addWidget(ui.label("Open a folder to see its C, C++ and D files, with the ones you can "
                                     "run marked by a green dot.", "faint", wrap=True))
        empty_lay.addWidget(ui.row(ui.button("Open folder...", window.browse_folder, primary=True)))
        empty_lay.addStretch(1)
        lay.addWidget(self.empty, 1)

        self.all_files = QCheckBox("Show other files")
        self.all_files.setChecked(bool(window.settings.get("explorer_all_files", False)))
        self.all_files.toggled.connect(self._all_files_toggled)
        lay.addWidget(self.all_files)
        legend = ui.row(ui.Dot("ok"), ui.label("defines main(): F5 runs it", "faint"), spacing=4)
        lay.addWidget(legend)
        self.summary = ui.label("", "faint", wrap=True)
        lay.addWidget(self.summary)

        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(lambda _: self._debounce.start())
        self._debounce = QTimer(self)                # a "git checkout" fires dozens of events: scan once
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(300)
        self._debounce.timeout.connect(self.refresh)
        self._show_tree(False)
        ui.theme_events.changed.connect(lambda: self._rebuild(self.scan) if self.scan else None)

    # ----------------------------------------------------------- folder
    def _show_tree(self, shown: bool) -> None:
        self.tree.setVisible(shown)
        self.empty.setVisible(not shown)
        for w in (self.b_refresh, self.b_close, self.summary):
            w.setVisible(shown)

    def open(self, folder: Path, on_done=None) -> None:
        """Show `folder`. The tree fills in when the first scan finishes; on_done runs then."""
        self.folder = Path(folder).resolve()
        self._gen += 1
        self._callbacks.clear()
        self.title.setText(self.folder.name or str(self.folder))
        self.title.setToolTip(str(self.folder))
        self.tree.blockSignals(True)
        self.tree.clear()
        self.tree.blockSignals(False)
        self._items.clear()
        self.scan = None
        self._show_tree(True)
        self.summary.setText("Scanning...")
        self.refresh(on_done)

    def close_folder(self) -> None:
        self.folder = None
        self._gen += 1
        self._callbacks.clear()
        self.scan = None
        self.tree.clear()
        self._items.clear()
        if self.watcher.directories():
            self.watcher.removePaths(self.watcher.directories())
        self.title.setText("No folder open")
        self.title.setToolTip("")
        self._show_tree(False)
        self.window.settings.set("folder", None)

    def refresh(self, on_done=None) -> None:
        """Scan the folder again, in the background. Cheap to call often."""
        if not self.folder:
            return
        if on_done:
            self._callbacks.append(on_done)
        if self.scanning:
            self._again = True
            return
        self._start_scan()

    def _start_scan(self) -> None:
        folder, all_files, gen = self.folder, self.all_files.isChecked(), self._gen
        self.scanning, self._again = True, False
        scanner = self.scanner

        def work():
            try:
                outcome = ("ok", scanner.scan(folder, all_files)) if folder.is_dir() else ("gone", None)
            except Exception as exc:  # noqa: BLE001  (shown in the console, never a crash)
                outcome = ("error", exc)
            with self._result_lock:
                self._result = (gen, outcome)

        threading.Thread(target=work, daemon=True).start()
        self._poll.start()

    def _collect(self) -> None:
        with self._result_lock:
            result, self._result = self._result, None
        if result is None:
            return
        self._poll.stop()
        self.scanning = False
        self.last_scan = time.monotonic()
        gen, (status, value) = result
        if gen != self._gen:                          # the folder changed while scanning
            if self.folder:
                self._start_scan()
            return
        if status == "gone":
            self.window.console.write(f"error: {self.folder} no longer exists.")
            self.close_folder()
            return
        if status == "error":
            self.window.console.write(f"error: could not scan {self.folder}: {value}")
        else:
            self._apply(value)
        callbacks, self._callbacks = self._callbacks, []
        for cb in callbacks:
            cb()
        if self._again:
            self._start_scan()
        elif status == "ok" and value.unchecked:      # huge folder: finish reading for main() shortly
            QTimer.singleShot(200, self.refresh)

    def _apply(self, scan: project.Scan) -> None:
        if self.scan is None or self._shape(scan) != self._shape(self.scan):
            self._rebuild(scan)
        self.scan = scan
        self.summary.setText(scan.summary())
        old = set(self.watcher.directories())
        new = set(project.watched_dirs(scan))
        if old - new:
            self.watcher.removePaths(list(old - new))
        if new - old:
            self.watcher.addPaths(list(new - old))

    @staticmethod
    def _shape(scan: project.Scan) -> list[tuple[str, str, bool]]:
        def walk(node):
            for c in node.children:
                yield (str(c.path), c.kind, c.runnable)
                if c.kind == "dir":
                    yield from walk(c)
        return list(walk(scan.root))

    def _rebuild(self, scan: project.Scan) -> None:
        """Redraw the tree, keeping which folders were collapsed and where it was scrolled."""
        collapsed = {p for p, item in self._items.items() if item.childCount() and not item.isExpanded()}
        scroll = self.tree.verticalScrollBar().value()
        self.tree.setUpdatesEnabled(False)            # one repaint at the end, no flicker
        self.tree.blockSignals(True)                  # clearing must not count as choosing a file
        self.tree.clear()
        self._items.clear()

        def add(parent, node: project.Node) -> None:
            for child in node.children:
                item = QTreeWidgetItem(parent, [child.name])
                item.setIcon(0, ui.file_icon(child.kind, child.runnable))
                item.setData(0, PATH_ROLE, str(child.path))
                item.setData(0, IS_DIR_ROLE, child.kind == "dir")   # the palette lists files without a stat
                if child.kind == "dir":
                    item.setToolTip(0, str(child.path))
                    add(item, child)
                    item.setExpanded(str(child.path) not in collapsed)
                else:
                    tip = KIND_TIPS[child.kind]
                    if child.runnable:
                        tip += "  ·  defines main(): F5 builds and runs it"
                    item.setToolTip(0, f"{tip}\n{child.path}")
                    if child.kind == "other":
                        item.setForeground(0, QColor(ui.FAINT))
                self._items[str(child.path)] = item

        add(self.tree.invisibleRootItem(), scan.root)
        self.tree.blockSignals(False)
        self.tree.setUpdatesEnabled(True)
        self.tree.verticalScrollBar().setValue(scroll)
        self.select(self.window.file, scroll_to=False)

    def _all_files_toggled(self, on: bool) -> None:
        self.window.settings.set("explorer_all_files", on)
        self.window.save_soon()
        self._gen += 1                                # a scan of the old kind is now stale
        self.scan = None                              # force a redraw
        self.refresh()

    def select(self, path: Path | None, scroll_to: bool = True) -> None:
        """Highlight the launcher's current file, if it is in this folder."""
        item = self._items.get(str(path)) if path else None
        self.tree.blockSignals(True)
        if item:
            if self.tree.currentItem() is not item:
                self.tree.setCurrentItem(item)
            if scroll_to:
                self.tree.scrollToItem(item)
        else:
            self.tree.clearSelection()
        self.tree.blockSignals(False)

    def contains(self, path: Path | None) -> bool:
        return bool(path and str(path) in self._items)

    # ------------------------------------------------------ interaction
    @staticmethod
    def _path(item: QTreeWidgetItem | None) -> Path | None:
        return Path(item.data(0, PATH_ROLE)) if item else None

    def _chosen(self, item: QTreeWidgetItem | None) -> None:
        path = self._path(item)
        if path and project.file_kind(path) in LANG_LABEL and path != self.window.file:
            self.window.set_file(path)

    def _activated(self, item: QTreeWidgetItem, _col: int = 0) -> None:
        """Double-click or Enter: open files in VS Code, as VS Code's own explorer does."""
        path = self._path(item)
        if path and path.is_file():
            self.window.open_in_vscode(path)

    def _menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        path = self._path(item)
        if not path:
            return
        menu = QMenu(self)
        kind = "dir" if path.is_dir() else project.file_kind(path)
        if kind in LANG_LABEL:
            busy = self.window.tasks.busy
            mode = self.window.mode()
            run = menu.addAction(f"{toolchain.MODE_TEXT[mode]}   F5",
                                 lambda: (self.window.set_file(path), self.window.run()))
            run.setEnabled(not busy)
            other = menu.addMenu("Run as")
            other.setEnabled(not busy)
            for key in toolchain.MODE_KEYS:
                other.addAction(toolchain.MODE_TEXT[key],
                                lambda k=key: (self.window.set_file(path), self.window.run(k)))
            build = menu.addAction("Build   Ctrl+B", lambda: (self.window.set_file(path), self.window.build()))
            build.setEnabled(not busy)
            menu.addSeparator()
        if kind != "dir":
            menu.addAction("Open in VS Code", lambda: self.window.open_in_vscode(path))
        menu.addAction("Show in file manager", lambda: system.open_folder(path if kind == "dir" else path.parent))
        menu.exec(self.tree.viewport().mapToGlobal(pos))


class _Limit:
    """A time limit for one run: kills the program (and its children) when it runs out.
    `fired` says whether it did. A limit of 0 never fires."""

    def __init__(self, proc: subprocess.Popen, seconds: float):
        self.fired = False
        self._proc = proc
        self._timer = threading.Timer(seconds, self._expire) if seconds > 0 else None
        if self._timer:
            self._timer.daemon = True

    def start(self) -> None:
        if self._timer:
            self._timer.start()

    def _expire(self) -> None:
        if self._proc.poll() is None:
            self.fired = True
            system.kill_tree(self._proc)

    def cancel(self) -> None:
        if self._timer:
            self._timer.cancel()


def command_tokens(cmd: list[str], folder: Path) -> list[tuple[str, str]]:
    """The compiler command as (kind, text) pairs, paths shown relative to the file's folder
    (-I../common, build/a.exe). kind: compiler, file, include, flag."""
    def rel(path: str) -> str:
        try:
            r = os.path.relpath(path, folder)
        except ValueError:                        # another drive on Windows
            return path
        return path if r.startswith(".." + os.sep + ".." + os.sep + "..") else r.replace(os.sep, "/")

    out: list[tuple[str, str]] = [("compiler", Path(cmd[0]).stem)]
    after_o = False
    for c in cmd[1:]:
        if c == "-fdiagnostics-color=never":       # for the Output panel, not a choice of yours
            continue
        if after_o:
            out.append(("file", rel(c)))
            after_o = False
        elif c == "-o":
            out.append(("flag", c))
            after_o = True
        elif c.startswith(("-of=", "-od=")):           # DMD and LDC: the output and the objects' folder
            out.append(("file" if c[2] == "f" else "flag", c[:4] + rel(c[4:])))
        elif c.startswith("-I") and len(c) > 2:
            head = c[:3] if c[2] == "=" else c[:2]
            out.append(("include", head + rel(c[len(head):])))
        elif not c.startswith("-") and Path(c).suffix:
            out.append(("file", rel(c)))
        else:
            out.append(("flag", c))
    return [(k, system.format_cmd([t])) for k, t in out]


def command_html(tokens: list[tuple[str, str]]) -> str:
    """The command in colour: the compiler and the files stand out, the flags stay quiet."""
    import html
    colour = {"compiler": ui.TEXT, "file": ui.TEXT, "include": ui.ACCENT, "flag": ui.MUTED}
    parts = []
    for kind, text in tokens:
        weight = "font-weight:600;" if kind in ("compiler", "file") else ""
        # A word joiner after / and - : Qt would otherwise break "build/a.exe" across two lines.
        body = html.escape(text).replace("/", "/\u2060").replace("-", "-\u2060")
        parts.append(f'<span style="color:{colour[kind]};{weight}">{body}</span>')
    return " ".join(parts)


class LauncherWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("C/C++ DevKit Launcher")
        self.resize(1440, 820)
        self.setMinimumSize(1180, 600)
        self.settings = system.Settings("launcher")
        self.proc: subprocess.Popen | None = None
        self.file: Path | None = None
        self.mini: MiniCard | None = None
        self.compilers: dict[str, toolchain.CompilerInfo] = {}   # per language, once the search is done
        self._compilers: dict[str, str | None] = {}   # found once, not on every keystroke
        s = self.settings
        self.std_by_lang: dict[str, str] = dict(toolchain.DEFAULT_STANDARD, **s.get("standards", {}))
        self.flags_by_setting: dict[str, str] = {lang.flags_setting: str(s.get(lang.flags_setting, "") or "")
                                                 for lang in languages.LANGUAGES.values()}
        self.last_output: Path | None = None
        self.show_hints = True                        # read on the UI thread before each build
        self._save_timer = QTimer(self)               # many quick changes, one write to disk
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self._save)

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(12)
        outer.addWidget(self._build_header())
        body = QHBoxLayout()
        body.setSpacing(14)
        self.explorer = Explorer(self)
        body.addWidget(self.explorer)
        body.addWidget(self._build_panel())
        body.addWidget(self._build_output(), 1)
        outer.addLayout(body, 1)

        self.tasks = ui.TaskRunner(self.console)
        self.tasks.busy_changed.connect(self._on_busy)
        self.hud = ui.Hud(root)

        for key, slot in (("Ctrl+O", self.browse), ("Ctrl+Shift+O", self.browse_folder), ("Ctrl+B", self.build),
                          ("F5", self.run), ("Shift+F5", self.stop), ("Ctrl+N", self.new_file),
                          ("Ctrl+K", self.open_palette), ("Ctrl+P", self.open_palette),
                          ("Ctrl+Shift+P", self.open_palette), ("Ctrl+=", lambda: self.zoom_output(1)),
                          ("Ctrl++", lambda: self.zoom_output(1)), ("Ctrl+-", lambda: self.zoom_output(-1)),
                          ("Ctrl+0", lambda: self.zoom_output(0)), ("Ctrl+S", self.save_file),
                          ("Ctrl+F", self.editor_panel.show_find), ("Ctrl+G", self.editor_panel.ask_line),
                          (REPLACE_KEY, self.editor_panel.show_replace), ("Ctrl+R", self.go_to_function),
                          ("Ctrl+Shift+M", self.show_mini)):
            QShortcut(QKeySequence(key), self, slot)

        # Any option change updates the command preview.
        for box in self.checks.values():
            box.toggled.connect(self._update_preview)
        self.lang.changed.connect(self._lang_changed)
        self.std.currentTextChanged.connect(self._std_changed)
        self.opt.changed.connect(lambda _: self._update_preview())
        self.extra.textChanged.connect(self._extra_changed)
        self.mode_box.currentIndexChanged.connect(self._mode_changed)
        self.console.on_location = self._open_location
        self.editor_panel.saved.connect(self._file_saved)
        self.editor_panel.changed_on_disk.connect(self._file_saved)
        self.editor_panel.b_vscode.clicked.connect(self._editor_to_vscode)
        self.editor_panel.editor.set_autocomplete(self.checks["autocomplete"].isChecked())
        self.checks["autocomplete"].toggled.connect(self.editor_panel.editor.set_autocomplete)
        self.editor_panel.editor.set_param_hints(self.checks["param_hints"].isChecked())
        self.checks["param_hints"].toggled.connect(self.editor_panel.editor.set_param_hints)
        self.limit_box.valueChanged.connect(lambda *_: self.save_soon())
        self._rerun_timer = QTimer(self)              # "run on save": one run per burst of saves
        self._rerun_timer.setSingleShot(True)
        self._rerun_timer.setInterval(300)
        self._rerun_timer.timeout.connect(self._run_after_save)

        last = s.get("file")
        if last and Path(last).is_file():
            self.set_file(Path(last))
        else:
            self._update_preview()
        folder = s.get("folder")
        if folder and Path(folder).is_dir():
            self.explorer.open(Path(folder))
        self._mode_changed()
        if s.get("output_size"):
            f = self.console.font()
            f.setPointSize(int(s.get("output_size")))
            self.console.setFont(f)
        self.console.write("Open a folder (Ctrl+Shift+O), a file (Ctrl+O) or start a new one (Ctrl+N), "
                           "then press F5 to build and run. Ctrl+K searches everything.", "muted")
        self.tasks.run("Looking for compilers...",
                       lambda: {lang: toolchain.compiler_info(lang) for lang in LANG_LABEL}, self._show_compilers)

    # ------------------------------------------------------------ layout
    def _build_header(self) -> QWidget:
        self.compiler_pill = ui.label("Checking compilers...", "pill")
        self.b_new = ui.button("New", self.new_file, icon="doc.plus")
        self.b_new.setToolTip("New file from a template (Ctrl+N)")
        self.b_search = ui.button("", self.open_palette, icon="search", tool=True)
        self.b_search.setToolTip("Search files and actions (Ctrl+K)")
        self.b_mini = ui.button("", self.show_mini, icon="mini", tool=True)
        self.b_mini.setToolTip("Mini card: a small window to keep beside VS Code (Ctrl+Shift+M)")
        self.b_look = ui.button("", tool=True, icon="appearance")
        self.b_look.setToolTip("Appearance: light, dark, accent colour, font")
        self.b_look.clicked.connect(self._appearance_menu)
        self.b_build = ui.button("Build", self.build, icon="hammer")
        self.b_build.setToolTip("Build (Ctrl+B)")
        self.b_run = ui.button("Run", lambda: self.run(), primary=True, icon="play")
        self.b_run.setToolTip("F5")
        self.b_stop = ui.button("", self.stop, icon="stop", tool=True)
        self.b_stop.setToolTip("Stop (Shift+F5)")
        self.b_stop.setEnabled(False)

        # Xcode's activity view: file, state, progress, in the middle of the toolbar.
        self.activity = ui.ActivityView()
        self.status_dot = self.activity.dot
        self.status_label = self.activity.status
        self.progress = self.activity.progress
        self.b_show = ui.button("Show", self.show_output, flat=True)
        self.b_show.setToolTip("Open the folder that holds the executable just made")
        self.b_show.hide()
        self.activity.extra.addWidget(self.b_show)

        left = ui.row(ui.label("Launcher", "title"), self.compiler_pill, spacing=10)
        right = ui.row(self.b_mini, self.b_look, self.b_search, self.b_new, ui.divider_v(), self.b_build, self.b_run,
                       self.b_stop, spacing=8, stretch_end=False)
        bar = QWidget()
        bar.setObjectName("toolbar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(left, 1)
        lay.addWidget(self.activity, 2)
        lay.addWidget(right, 1, Qt.AlignmentFlag.AlignRight)
        return bar

    def _appearance_menu(self) -> None:
        menu = ui.appearance_menu(self)
        menu.exec(self.b_look.mapToGlobal(self.b_look.rect().bottomLeft()))

    def _build_panel(self) -> QWidget:
        """The options, as System Settings shows them: captions over grouped lists, a title on
        the left of each row and its control (switch, menu, field) on the right."""
        s = self.settings
        content = QWidget()
        content.setObjectName("row")
        lay = QVBoxLayout(content)
        lay.setContentsMargins(2, 0, 10, 12)
        lay.setSpacing(6)
        self.groups: list[ui.Group] = []

        def group(title: str) -> ui.Group:
            if self.groups:
                lay.addSpacing(10)
            lay.addWidget(ui.section(title))
            g = ui.Group()
            lay.addWidget(g)
            self.groups.append(g)
            return g

        self.checks: dict[str, QCheckBox] = {}
        self.switch_rows: dict[str, ui.SwitchRow] = {}

        def switch(g: ui.Group, key: str, title: str, tip: str, default: bool) -> ui.SwitchRow:
            """One line per switch: what it does in detail is in the tooltip, not under it."""
            r = ui.SwitchRow(title, "", bool(s.get(key, default)), tip)
            self.checks[key] = r.box
            self.switch_rows[key] = r
            g.add(r)
            return r

        # ---- file
        g = group("File")
        self.file_label = ui.label("No file selected", "rowtitle")
        self.file_dir = ui.label("Open a file or a folder to start.", "rowdetail")
        head = QWidget()
        head.setObjectName("grouprow")
        hl = QVBoxLayout(head)
        hl.setContentsMargins(14, 8, 12, 8)
        hl.setSpacing(1)
        hl.addWidget(self.file_label)
        hl.addWidget(self.file_dir)
        g.add(head)
        self.recent_btn = ui.button("Recent", flat=True)
        self.recent_btn.setProperty("hasmenu", True)
        self.recent_menu = QMenu(self)
        self.recent_btn.setMenu(self.recent_menu)
        buttons = ui.row(ui.button("Open", self.browse, flat=True), ui.button("Folder", self.browse_folder, flat=True),
                         self.recent_btn, ui.button("VS Code", self.edit_in_vscode, flat=True), spacing=0)
        buttons.layout().setContentsMargins(6, 4, 6, 4)
        g.add(buttons)
        self._fill_recent()

        # ---- compiler: language, standard, optimisation, the checks people switch often
        g = group("Compiler")
        lang = s.get("language", "cpp")
        lang = lang if lang in LANG_LABEL else "cpp"
        self.lang = ui.Segmented(list(LANG_LABEL.values()), LANG_LABEL[lang])
        g.add(ui.FieldRow("Language", self.lang))
        self.std = ui.ComboBox()
        self.std.addItems(toolchain.STANDARDS[lang])
        self.std.setCurrentText(self.std_by_lang[lang])
        self.std.setMinimumWidth(110)
        g.add(ui.FieldRow("Standard", self.std))
        self.opt = ui.Segmented(toolchain.OPTIMISATIONS, s.get("optimisation", "-O0"))
        opt_row = g.add(ui.FieldRow("Optimisation", self.opt, stacked=True))
        opt_row.setToolTip("-O0 to debug (every line runs as written), -O2 or -O3 for speed.")
        switch(g, "warnings", "Warnings", "-Wall -Wextra -Wpedantic (-wi for D): the compiler points out likely mistakes.", True)
        switch(g, "debug", "Debug information", "-g: the debugger and crash reports can show your lines.", True)
        switch(g, "sanitize", "Memory checks",
                     "AddressSanitizer and UBSan (-fsanitize=address,undefined): out-of-bounds, use after free, "
                     "leaks and overflow stop the program with the line. About twice as slow.", False)
        switch(g, "ub_trap", "Stop on undefined behaviour",
               "-fsanitize=undefined (trap): overflow, bad shifts and similar bugs stop the program "
               "instead of giving wrong results.", False)

        # ---- run
        g = group("Run")
        self.run_group = g
        self.mode_box = ui.ComboBox()
        for key in toolchain.MODE_KEYS:
            self.mode_box.addItem(toolchain.MODE_TEXT[key], key)
        saved = s.get("run_mode") or ("terminal" if s.get("external") else "here")   # 1.3.0 had a checkbox
        self.mode_box.setCurrentIndex(toolchain.MODE_KEYS.index(saved) if saved in toolchain.MODE_KEYS else 0)
        self.mode_row = g.add(ui.FieldRow("F5 runs", self.mode_box, " ", stacked=True))
        self.mode_help = self.mode_row.detail

        self.args = QLineEdit(s.get("args", ""))
        self.args.setPlaceholderText("arg1 arg2")
        self.args_row = g.add(ui.FieldRow("Arguments", self.args, stacked=True))

        self.stdin_box = QPlainTextEdit()
        self.stdin_box.setFont(ui.mono_font())
        self.stdin_box.setPlaceholderText("4 8 15 16 23 42\n(paste a whole sample: several lines, test cases...)")
        self.stdin_row = g.add(ui.FieldRow("Input", self.stdin_box, stacked=True))
        self.stdin_label = self.stdin_row.label
        self.stdin_box.textChanged.connect(self._input_changed)

        self.expected_box = QPlainTextEdit()
        self.expected_box.setFont(ui.mono_font())
        self.expected_box.setPlaceholderText("Empty: <name>.out or <name>.ans")
        self.expected_row = g.add(ui.FieldRow("Expected output", self.expected_box, stacked=True))
        self.expected_label = self.expected_row.label
        self.expected_box.textChanged.connect(lambda: self._fit_box(self.expected_box))
        self._file_io = toolchain.FileIO()          # the files the current program reads and writes
        for box in (self.stdin_box, self.expected_box):
            self._fit_box(box)

        self.limit_box = ui.SpinBox()
        self.limit_box.setRange(0, 600)
        self.limit_box.setSuffix(" s")
        self.limit_box.setSpecialValueText("None")
        self.limit_box.setValue(int(s.get("time_limit", 0)))
        self.limit_box.setFixedWidth(96)
        self.limit_row = g.add(ui.FieldRow("Time limit", self.limit_box))
        self.limit_row.setToolTip("Stop the program after this many seconds and report 'time limit exceeded'.")

        self.runs_box = ui.SpinBox()
        self.runs_box.setRange(2, 1000)
        self.runs_box.setValue(int(s.get("bench_runs", 10)))
        self.runs_box.setFixedWidth(96)
        self.runs_row = g.add(ui.FieldRow("Number of runs", self.runs_box))

        switch(g, "run_on_save", "Run again on every save",
               "Each time the file is saved (here with Ctrl+S, or in VS Code), F5 is pressed for you.", False)

        # ---- more: what people set once, folded away
        lay.addSpacing(10)
        self.more = ui.Disclosure("More options", bool(s.get("more_options", False)))
        self.more.toggled.connect(lambda _on: self.save_soon())
        lay.addWidget(self.more)
        more = ui.Group()
        self.more.body_layout.addWidget(more)
        self.groups.append(more)
        switch(more, "werror", "Treat warnings as errors", "-Werror (-w for D): a warning stops the build.", False)
        switch(more, "gnu", "GNU extensions", "gnu17 instead of c17, gnu++20 instead of c++20.", False)
        switch(more, "whole_folder", "Compile every file in the folder",
               "For programs split into several source files. The modules a D file imports are always compiled.", False)
        if not system.IS_MAC:                     # macOS does not allow fully static executables
            switch(more, "static", "Static link", "-static: the executable runs on a PC without the compiler.", False)
        switch(more, "hints", "Explain errors in plain English",
               "After a failed build or a crash, a hint line says what the message means and the usual fix.", True)
        self.extra = QLineEdit(self.flags_by_setting[languages.LANGUAGES[lang].flags_setting])
        self.extra.setPlaceholderText(languages.LANGUAGES[lang].flags_example)
        extra_row = more.add(ui.FieldRow("Extra flags", self.extra, stacked=True))
        extra_row.setToolTip("Added to every build; D keeps its own, because its flags are not GCC's. Headers in a "
                             "folder near the file (common/, include/...) are found without -I.")
        self.more.body_layout.addSpacing(10)
        self.more.body_layout.addWidget(ui.section("Editor"))
        editor = ui.Group()
        self.more.body_layout.addWidget(editor)
        self.groups.append(editor)
        switch(editor, "autocomplete", "Suggest names while typing",
               "Keywords, the standard library and your names; Tab or Enter accepts, Ctrl+Space asks.", True)
        switch(editor, "param_hints", "Parameter hints",
               "Above the cursor while you type a call: printf(, std::sort(, your own functions. "
               "Ctrl+Shift+Space asks.", True)
        lay.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.verticalScrollBar().setSingleStep(24)
        scroll.setWidget(content)
        scroll.setFixedWidth(372)
        return scroll

    def _build_output(self) -> QWidget:
        self.editor_panel = EditorPanel()
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(10)
        self.splitter.addWidget(self.editor_panel)
        self.splitter.addWidget(self._build_results())
        sizes = self.settings.get("split") or [460, 300]
        self.splitter.setSizes([int(x) for x in sizes])
        self.splitter.splitterMoved.connect(lambda *_: self.save_soon())
        return self.splitter

    def _build_results(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        prev, prev_lay = ui.card()
        prev_lay.setContentsMargins(14, 8, 8, 12)
        prev_lay.setSpacing(4)
        self.b_copy_cmd = ui.button("Copy", self._copy_command, flat=True)
        self.b_copy_cmd.setToolTip("Copy the full command, ready to paste in a terminal")
        prev_lay.addWidget(ui.row(ui.label("COMMAND", "caps"), "stretch", self.b_copy_cmd, stretch_end=False))
        self.preview = ui.label("", None, wrap=True)
        self.preview.setFont(ui.mono_font(9))
        self.preview.setTextFormat(Qt.TextFormat.RichText)
        self.preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.preview_plain = ""                   # the command as shown, without the colours
        prev_lay.addWidget(self.preview)
        lay.addWidget(prev)
        ui.theme_events.changed.connect(lambda: self._update_preview(force=True))

        out_frame, self.console = ui.console_panel("Output  (double-click an error to open it)")
        lay.addWidget(out_frame, 1)
        return w

    # ------------------------------------------------------------ state
    def _show_compilers(self, found) -> None:
        self._compilers.clear()
        self.compilers = found if isinstance(found, dict) else {}
        self._lang_changed(self.lang.value())       # hide standards this GCC cannot compile

    def _show_compiler_pill(self) -> None:
        """The compiler of the chosen language, or what to install."""
        lang = self._lang()
        if lang not in self.compilers:              # the search is still running
            return
        info = self.compilers[lang]
        if not info.path:
            what = "D compiler" if lang == "d" else "GCC"
            self._pill(f"{what} not found: install the {languages.LANGUAGES[lang].pack}", ui.ERR)
        elif info.is_clang:
            self._pill("Only Apple Clang found: install GCC from the Classic pack", ui.WARN)
        else:
            self._pill(info.title(), ui.OK)

    @property
    def compiler_version(self) -> str | None:
        """Of the chosen language's compiler: part of the rebuild record."""
        info = self.compilers.get(self._lang())
        return info.version if info and not info.is_clang else None

    @property
    def gcc_major(self) -> int:
        return toolchain.gcc_major(self.compiler_version)

    def _compiler(self, lang: str) -> str:
        if lang not in self._compilers:
            self._compilers[lang] = toolchain.find_compiler(lang)
        return self._compilers[lang] or toolchain.compiler_name(lang)

    def _pill(self, text: str, color: str) -> None:
        self.compiler_pill.setText(text)
        self.compiler_pill.setStyleSheet(f"color: {color};")

    def _lang(self) -> str:
        return LABEL_LANG.get(self.lang.value(), "cpp")

    def _lang_changed(self, value: str) -> None:
        lang = LABEL_LANG[value]
        allowed = toolchain.supported_standards(lang, self.gcc_major)
        wanted = self.std_by_lang[lang]
        self.std.blockSignals(True)
        self.std.clear()
        self.std.addItems(allowed)
        self.std.setCurrentText(wanted if wanted in allowed else toolchain.DEFAULT_STANDARD[lang])
        self.std.blockSignals(False)
        self.std.setEnabled(len(allowed) > 1)
        self.std.setToolTip("" if len(allowed) > 1 else "D has one standard: the compiler's version decides.")
        language = languages.LANGUAGES[lang]
        self.extra.blockSignals(True)               # D's flags are not GCC's: each keeps its own
        self.extra.setText(self.flags_by_setting[language.flags_setting])
        self.extra.setPlaceholderText(language.flags_example)
        self.extra.blockSignals(False)
        problems = toolchain.option_problems(lang, self._compiler(lang))
        for key in ("sanitize", "ub_trap", "gnu", "static"):
            if key in self.switch_rows:
                self.switch_rows[key].set_available(problems.get(key, ""))
        self._show_compiler_pill()
        self._update_preview()

    def _extra_changed(self, text: str) -> None:
        self.flags_by_setting[languages.LANGUAGES[self._lang()].flags_setting] = text
        self._update_preview()

    def _std_changed(self, value: str) -> None:
        if value:
            self.std_by_lang[self._lang()] = value
        self._update_preview()

    def _checked(self, key: str) -> bool:
        box = self.checks.get(key)
        return bool(box and box.isChecked())

    def options(self) -> toolchain.BuildOptions:
        return toolchain.BuildOptions(
            language=self._lang(), standard=self.std.currentText(), optimisation=self.opt.value(),
            warnings=self._checked("warnings"), debug=self._checked("debug"), werror=self._checked("werror"),
            ub_trap=self._checked("ub_trap"), static=self._checked("static"), gnu=self._checked("gnu"),
            sanitize=self._checked("sanitize"),
            extra_flags=self.extra.text(), gcc_major=self.gcc_major,
        )

    def mode(self) -> str:
        return self.mode_box.currentData() or "here"

    def _mode_changed(self, *_) -> None:
        mode = self.mode()
        self.mode_help.setText(toolchain.MODE_SHORT.get(mode, ""))
        self.mode_row.setToolTip(toolchain.MODE_HELP[mode])
        self.b_run.setText(" " + toolchain.MODE_BUTTON[mode])
        self.b_run.setToolTip(f"{toolchain.MODE_HELP[mode]}  (F5)")
        uses_input = mode in ("here", "check", "bench", "compare")
        self.stdin_row.setVisible(uses_input)
        self._update_input_label()
        self.expected_row.setVisible(mode == "check")
        self.runs_row.setVisible(mode in ("bench", "compare"))
        self.limit_row.setVisible(mode in ("here", "check", "tests"))
        self.args_row.setVisible(mode not in toolchain.NO_RUN_MODES)
        self.args.setEnabled(mode not in ("exe", *toolchain.NO_RUN_MODES))
        self.run_group.refresh()
        self._update_preview()
        self.save_soon()

    BOX_LINES = (3, 12)                             # the Input and Expected boxes grow from 3 to 12 lines

    def _fit_box(self, box: QPlainTextEdit) -> None:
        """Tall enough for what was pasted, so a sample of several lines can be checked at a glance."""
        lines = max(self.BOX_LINES[0], min(self.BOX_LINES[1], box.blockCount()))
        height = int(lines * box.fontMetrics().lineSpacing() + 2 * box.document().documentMargin() + 6)
        if box.height() != height:
            box.setFixedHeight(height)

    def _input_changed(self) -> None:
        self._fit_box(self.stdin_box)
        self._update_input_label()

    def _update_input_label(self) -> None:
        """'Input  (sent to stdin)  ·  11 lines, 21 values': what the program will get, at a glance."""
        mode, io = self.mode(), self._file_io
        if io.input:
            where = f"written to {io.input}" + ("" if self.stdin_box.toPlainText().strip() else
                                                f"; empty: {io.input} next to the file")
        elif mode == "check":
            where = "empty: <name>.in"
        else:
            where = "sent to stdin"
        text = toolchain.clean_input(self.stdin_box.toPlainText())
        count = ""
        if text:
            lines, values = sum(1 for ln in text.split("\n") if ln.strip()), len(text.split())
            count = f"  ·  {lines} line{'s' * (lines != 1)}, {values} value{'s' * (values != 1)}"
        self.stdin_label.setText(f"Input  ({where}){count}")

    def _command(self, mode: str = "here") -> Plan | None:
        """The build for `mode`: the normal one, the standalone one (dist/) or the debug one."""
        if not self.file:
            return None
        lang = self._lang()
        compiler = self._compiler(lang)
        sources = self._sources(self._checked("whole_folder"))
        return plan_for(self.file, mode, compiler, sources, self.options())

    def _sources(self, whole_folder: bool) -> list[Path]:
        """collect_sources, remembered until the folder changes: the preview asks for it on
        every keystroke, and listing a folder of 300 files each time made typing lag."""
        if not whole_folder:
            return [self.file]
        try:
            stamp = self.file.parent.stat().st_mtime_ns
        except OSError:
            stamp = None
        key = (self.file, stamp, self._lang())
        if getattr(self, "_sources_key", None) != key:
            self._sources_key, self._sources_val = key, toolchain.collect_sources(self.file, True)
        return self._sources_val

    def _update_preview(self, *_, force: bool = False):
        plan = self._command(self.mode()) if hasattr(self, "mode_box") else self._command()
        if not plan:
            self.preview_plain = ""
            self.preview.setText(f'<span style="color:{ui.MUTED}">Open a file to see the compiler command.</span>')
            self.b_copy_cmd.setEnabled(False)
            return
        self.b_copy_cmd.setEnabled(True)
        shown = command_tokens(plan.cmd, self.file.parent)
        text = " ".join(t for _, t in shown)
        if text == self.preview_plain and not force:   # an unchanged label is not laid out again
            return
        self.preview_plain = text
        self.preview.setText(command_html(shown))

    def _copy_command(self) -> None:
        plan = self._command(self.mode())
        if plan:
            QApplication.clipboard().setText(system.format_cmd(plan.cmd))
            self.hud.show_message("Command Copied")

    # ------------------------------------------------------------- files
    def browse(self) -> None:
        start = str(self.file.parent) if self.file else ""
        chosen, _ = QFileDialog.getOpenFileName(self._front(), f"Choose a {languages.names()} file", start,
                                                languages.file_filter())
        if chosen:
            self.set_file(Path(chosen))

    def browse_folder(self) -> None:
        start = str(self.explorer.folder or (self.file.parent if self.file else ""))
        chosen = QFileDialog.getExistingDirectory(self, "Choose a project folder", start)
        if chosen:
            self.open_folder(Path(chosen))

    def open_folder(self, folder: Path) -> None:
        """Show the folder in the explorer. Once it is scanned, if the current file is
        elsewhere, pick the folder's first file with a main(), so F5 works straight away."""
        self.explorer.open(folder, on_done=self._folder_ready)
        self.settings.set("folder", str(self.explorer.folder))
        self.save_soon()

    def _folder_ready(self) -> None:
        if not self.explorer.contains(self.file):
            first = self.explorer.scan.first_runnable() if self.explorer.scan else None
            if first:
                self.set_file(first)
        self.explorer.select(self.file)

    def set_file(self, path: Path) -> bool:
        """Make `path` the current file and show it in the editor. False if the user chose
        to stay on a file with unsaved changes."""
        # Absolute, because the compiler runs inside the file's folder: a relative path such as
        # "examples/c/a.c" would then point at examples/c/examples/c/a.c.
        path = Path(path).resolve()
        if path != self.file and not self._confirm_leave():
            self.explorer.select(self.file)
            return False
        lang = toolchain.detect_language(path)
        if lang is None:
            self.console.write(f"warning: {path.name} is not a {languages.extension_list()} file. Choose the language yourself.")
        elif lang != self._lang():
            self.lang.set_value(LANG_LABEL[lang])
            self._lang_changed(LANG_LABEL[lang])
        self.file = path
        self.file_label.setText(path.name)
        self.file_label.setProperty("role", None)
        self.file_label.style().unpolish(self.file_label)
        self.file_label.style().polish(self.file_label)
        folder = str(path.parent)
        width = 320                               # the panel is fixed-width: a long path is shortened in the middle
        self.file_dir.setText(self.file_dir.fontMetrics().elidedText(folder, Qt.TextElideMode.ElideMiddle, width))
        self.file_dir.setToolTip(folder)
        self.activity.set_file(path.name)
        self._file_io = toolchain.file_io_for(path, self.extra.text())
        self._update_input_label()
        if self.in_mini:
            self.mini.set_file(path)
        recent = [str(path)] + [r for r in self.settings.get("recent", []) if r != str(path)]
        self.settings.set("recent", recent[:8])
        self._fill_recent()
        self.explorer.select(path)
        if self.editor_panel.path != path or not self.editor_panel.dirty:
            self.editor_panel.load(path)
        self._update_preview()
        self.save_soon()                          # arrow keys in the tree: one write, not one per file
        return True

    # ------------------------------------------------------------- editor
    def _confirm_leave(self) -> bool:
        """Before the editor shows another file: save, discard or stay. True to go on."""
        panel = self.editor_panel
        if not panel.dirty:
            return True
        box = QMessageBox(self._front())
        box.setWindowTitle("Unsaved changes")
        box.setText(f"Save the changes to {panel.path.name}?")
        box.setInformativeText("If you do not save them, they are lost.")
        save = box.addButton("Save", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Don't save", QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        if box.clickedButton() is cancel:
            return False
        if box.clickedButton() is save:
            return panel.save()
        panel.editor.document().setModified(False)
        return True

    def save_file(self) -> None:
        if self.editor_panel.path and not self.editor_panel.dirty:
            self._file_saved(self.editor_panel.path)    # Ctrl+S with nothing new still re-runs on save
        else:
            self.editor_panel.save()

    def _file_saved(self, path) -> None:
        if self.checks["run_on_save"].isChecked() and self.file and Path(path) == self.file:
            self._rerun_timer.start()

    def _run_after_save(self) -> None:
        if self.tasks.busy:
            self.stop()                               # an old run of the old code: replace it
            QTimer.singleShot(200, self._run_after_save)
            return
        self.run()

    def _editor_to_vscode(self) -> None:
        if self.editor_panel.path:
            self.editor_panel.save()
            line = self.editor_panel.editor.textCursor().blockNumber() + 1
            if not system.open_in_vscode(self.editor_panel.path, line):
                self.console.write("warning: VS Code not found. Install the Classic pack.")

    def _open_location(self, name: str, line: int, column: int) -> bool:
        """Double-click on "file:line:col: error": show it in the editor. False lets the
        console fall back to VS Code (a file the editor cannot show)."""
        p = Path(name)
        if not p.is_absolute() and self.file:
            p = self.file.parent / p
        try:
            p = p.resolve()
        except OSError:
            return False
        if not p.is_file() or project.file_kind(p) == "other":
            return False
        if self.in_mini:                              # the card has no editor: VS Code is beside it
            return system.open_in_vscode(p, line)
        if p != self.editor_panel.path:
            if toolchain.detect_language(p) is not None:
                if not self.set_file(p):
                    return True
            else:                                     # a header: show it, keep building the same file
                if not self._confirm_leave():
                    return True
                self.editor_panel.load(p)
        self.editor_panel.editor.go_to(line, column)
        return True

    def _show_diagnostics(self, plan: Plan, lines: list[str]) -> None:
        panel = self.editor_panel
        if panel.path:
            diags = codetools.parse_diagnostics(lines, panel.path, plan.cwd)
            panel.editor.set_diagnostics(diags)
            first = next((d for d in diags if d.severity == "error"), None)
            if first:                                 # show the first error without a double-click
                panel.editor.go_to(first.line, first.column, focus=False)

    def _fill_recent(self) -> None:
        self.recent_menu.clear()
        recent = self.settings.get("recent", [])
        for r in recent:
            p = Path(r)
            action = self.recent_menu.addAction(f"{p.name}   ·   {p.parent}")
            action.triggered.connect(lambda _=False, path=p: self._open_recent(path))
        self.recent_btn.setEnabled(bool(recent))

    def _open_recent(self, path: Path) -> None:
        if path.is_file():
            self.set_file(path)
        else:
            self.console.write(f"error: {path} no longer exists.")

    def edit_in_vscode(self) -> None:
        if self.file:
            self.open_in_vscode(self.file)

    def open_in_vscode(self, path: Path) -> None:
        if not system.open_in_vscode(path):
            self.console.write("warning: VS Code not found. Install the Classic pack.")

    # ------------------------------------------------------- build & run
    def _needs_build(self, plan: Plan) -> bool:
        rebuild, reason = toolchain.needs_build(plan.out, plan.cmd, self.compiler_version, plan.sources)
        if rebuild and plan.out.exists():
            self.tasks.log(f"Rebuilding: {reason}.")
        return rebuild

    def _record_build(self, plan: Plan) -> None:
        record_build(plan, self.compiler_version)

    def _compile(self, plan: Plan) -> bool:
        cmd, out = plan.cmd, plan.out
        if not Path(cmd[0]).is_absolute() and not system.find_tool(cmd[0]):
            self.tasks.log(f"error: {toolchain.missing_compiler(plan.opts.language)}")
            self.tasks.ui(lambda: self._set_status("error", "Compiler not found"))
            return False
        self.tasks.ui(lambda: (self.b_stop.setEnabled(True), self._set_status("busy", "Compiling...")))
        start = time.perf_counter()
        rc, seen = compile_plan(plan, self.tasks.log, echo=True)
        took = time.perf_counter() - start
        self.tasks.ui(lambda: self._show_diagnostics(plan, seen))
        if rc == system.EXIT_CANCELLED:
            self.tasks.ui(lambda: self._set_status("error", "Build cancelled"))
            return False
        if rc == 0:
            self._record_build(plan)
            self.tasks.log(f"✓ Built {out.name} in {took:.2f} s")
            self.tasks.ui(lambda: self._set_status("ok", f"Built in {took:.2f} s"))
            return True
        self.tasks.log(f"error: build failed (exit {rc}).")
        self.tasks.ui(lambda: self.hud.show_message("Build Failed", "error"))
        if self.show_hints:
            found = hints.hints_for(seen)
            if found:
                self.tasks.log("──────────────────────────────")
                for h in found:
                    self.tasks.log(f"hint: {h}")
        self.tasks.ui(lambda: self._set_status("error", "Build failed"))
        return False

    def _build_if_needed(self, plan: Plan) -> bool:
        return not self._needs_build(plan) or self._compile(plan)

    def _ready(self, mode: str = "here") -> Plan | None:
        if self.tasks.busy:
            return None
        if not self.file:
            self.browse()
            if not self.file:
                return None
        if not self.file.is_file():
            self.console.write(f"error: {self.file} no longer exists.")
            return None
        if self.editor_panel.dirty and not self.editor_panel.save():
            self.console.write(f"error: could not save {self.editor_panel.path.name}; nothing was built.")
            return None
        self._save()
        self.show_hints = self.checks["hints"].isChecked()
        self.console.clear()
        self.b_show.hide()
        return self._command(mode)

    def build(self) -> None:
        plan = self._ready()
        if plan:
            self.tasks.run("Building...", lambda: self._compile(plan),
                           lambda ok: self.hud.show_message("Build Succeeded") if ok is True else None)

    def run(self, mode: str | None = None) -> None:
        """F5: build if needed, then do what the run mode says."""
        mode = mode or self.mode()
        plan = self._ready(mode)
        if not plan:
            return
        problem = toolchain.mode_problem(mode, plan.opts.language, plan.cmd[0])
        if problem:
            self.console.write(f"error: {problem}")
            self._set_status("error", "Not available here")
            return
        args = toolchain.split_flags(self.args.text())
        stdin_text = toolchain.clean_input(self.stdin_box.toPlainText())   # pasted from a web page, too
        expected = self.expected_box.toPlainText()
        # Read again at each run: the file may have been changed in VS Code since it was chosen.
        io = self._file_io = toolchain.file_io_for(plan.file, plan.opts.extra_flags)
        runs = self.runs_box.value()
        limit = float(self.limit_box.value())
        env = self._run_env(plan)
        jobs = {
            "here": lambda: self._run_here(plan, args, stdin_text, io, limit, env),
            "terminal": lambda: self._run_external(plan.out, args, plan.cwd),
            "exe": lambda: self._report_standalone(plan),
            "exe_run": lambda: (self._report_standalone(plan),
                                self._run_external(plan.out, args, plan.cwd, standalone=True)),
            "check": lambda: self._run_check(plan, args, stdin_text, expected, limit, env, io),
            "tests": lambda: self._run_tests(plan, args, limit, env, io),
            "bench": lambda: self._run_bench(plan, args, stdin_text, runs, io),
            "debug": lambda: self._run_debugger(plan, args),
        }

        if mode in toolchain.NO_RUN_MODES:
            self.tasks.run(f"{toolchain.MODE_TEXT[mode]}...",
                           lambda: self._show_assembly(plan) if mode == "asm" else self._show_vectorisation(plan))
            return

        if mode == "compare":
            self.tasks.run(f"{toolchain.MODE_TEXT[mode]}...", lambda: self._run_compare(plan, args, stdin_text, runs, io))
            return

        def job():
            if mode == "bench" and plan.opts.optimisation == "-O0":
                self.tasks.log("note: built with -O0, so times are slower than they could be. "
                               "Choose -O2 to measure real speed.")
            if self._build_if_needed(plan):
                jobs[mode]()
        self.tasks.run(f"{toolchain.MODE_TEXT[mode]}...", job)

    # ---------------------------------------------------------- run modes
    def _io_folder(self, plan: Plan, io: toolchain.FileIO, data: bytes | None) -> Path | None:
        """Where to run a program: next to its source, or for one that reads and writes files
        (USACO's freopen("paint.in", ...)) in build/files/<name>/ with its input file written there.
        None: it cannot run (it reads a file nobody gave it), and the reason is in the Output."""
        if not io:
            return plan.cwd
        folder, msg = toolchain.stage_input(io, plan.file, data)
        if folder is None:
            self.tasks.log(f"error: {msg}")
            self.tasks.ui(lambda: self._set_status("error", f"No input for {io.input}"))
            return None
        files = " and ".join(f for f in (f"reads {io.input}" if io.input else "",
                                         f"writes {io.output}" if io.output else "") if f)
        if folder != plan.cwd:
            self.tasks.log(f"note: {plan.file.name} {files} instead of the keyboard and the screen. "
                           f"It runs in {os.path.relpath(folder, plan.cwd)}, and its output file is shown below.")
        if msg:
            self.tasks.log(msg)
        return folder

    def _output_file(self, io: toolchain.FileIO, folder: Path, show: bool = True) -> str | None:
        """What the program wrote to its output file, shown in the Output panel."""
        text = toolchain.read_output_file(io, folder)
        if not io.output or not show:
            return text
        if text is None:
            self.tasks.log(f"note: the program did not write {io.output}.")
            return None
        self.tasks.log(f"── {io.output} " + "─" * max(4, 28 - len(io.output)))
        self.tasks.raw(text if text.endswith("\n") or not text else text + "\n")
        if not text.strip():
            self.tasks.log("(empty)")
        return text

    def _run_here(self, plan: Plan, args: list[str], stdin_text: str, io: toolchain.FileIO, limit: float,
                  env: dict) -> None:
        folder = self._io_folder(plan, io, stdin_text.encode("utf-8"))
        if folder is None:
            return
        rc, got = self._run_captured(plan.out, args, stdin_text, folder, collect=True, limit=limit, env=env)
        self._output_file(io, folder)
        if rc is not None and not got.strip() and not io.output and not stdin_text and self.show_hints:
            self.tasks.log("hint: the program printed nothing, and the Input box is empty, so it read nothing. "
                           "Paste the sample input in the Input box and press F5 again.")

    def _run_env(self, plan: Plan) -> dict:
        """The program's environment: the toolchain's folders on PATH, and readable sanitizer reports."""
        return toolchain.sanitizer_env() if plan.opts.sanitize else system.toolchain_env()

    def _popen(self, exe: Path, args: list[str], cwd: Path, env: dict | None = None, measure: bool = False,
               **kw) -> subprocess.Popen:
        """Start the program. With measure, through the devkit-run helper on Linux and macOS,
        so its peak memory can be read afterwards (proc.devkit_stats; see system.wait_with_usage)."""
        cmd = [str(exe), *args]
        stats = None
        helper = toolchain.memory_helper() if measure else None
        if helper:
            stats = exe.parent / f".{exe.name}.{os.getpid()}-{threading.get_ident()}.mem"
            cmd = [helper, str(stats), *cmd]
        proc = subprocess.Popen(cmd, cwd=cwd, env=env or system.toolchain_env(), **kw,
                                **({"creationflags": system.CREATE_NO_WINDOW} if system.IS_WINDOWS
                                   else {"start_new_session": True}))
        proc.devkit_stats = stats
        return proc

    def _run_external(self, exe: Path, args: list[str], cwd: Path, standalone: bool = False) -> None:
        # A standalone executable starts with the user's own environment, without GCC's
        # folders on PATH: if it still runs, it really does not need them.
        env = dict(os.environ) if standalone else system.toolchain_env()
        try:
            if system.IS_WINDOWS:
                # A batch file, not a "cmd /c ..." string: arguments with & or % stay literal.
                script = cwd / "build" / (exe.stem + "-run.cmd")
                script.parent.mkdir(parents=True, exist_ok=True)
                script.write_text(toolchain.windows_run_script(exe, args), encoding="utf-8", newline="")
                subprocess.Popen(["cmd.exe", "/c", str(script)], cwd=cwd, env=env,
                                 creationflags=system.CREATE_NEW_CONSOLE)
            else:
                system.open_terminal(system.format_cmd([str(exe), *args]) + '; echo; echo "[exit code $?]"', cwd)
        except (OSError, RuntimeError) as exc:
            self.tasks.log(f"error: could not open a terminal: {exc}")
            self.tasks.ui(lambda: self._set_status("error", "No terminal found"))
            return
        self.tasks.log(f"Started {exe.name} in a separate terminal.")
        self.tasks.ui(lambda: self._set_status("ok", "Running in a separate terminal"))

    def _run_captured(self, exe: Path, args: list[str], stdin_text: str, cwd: Path,
                      collect: bool = False, limit: float = 0, env: dict | None = None) -> tuple[int | None, str]:
        """Run in the Output panel. With collect=True also return what it printed.
        limit > 0 stops the program after that many seconds (time limit exceeded)."""
        self.tasks.log("$ " + system.format_cmd([exe.name, *args]))
        self.tasks.log("──────────────────────────────")
        try:
            proc = self._popen(exe, args, cwd, env, measure=True, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError as exc:
            self.tasks.log(f"error: could not start the program: {exc}")
            self.tasks.ui(lambda: self._set_status("error", "Could not start the program"))
            return None, ""
        self.proc = proc
        self.tasks.ui(lambda: (self.b_stop.setEnabled(True), self._set_status("busy", "Running...")))
        timed_out = self._start_limit(proc, limit)

        def feed():
            try:
                if stdin_text:
                    proc.stdin.write(stdin_text.encode("utf-8"))
                proc.stdin.close()
            except OSError:
                pass
        threading.Thread(target=feed, daemon=True).start()

        start = time.perf_counter()
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        kept: list[str] = []
        kept_size = 0
        tail = ""                                     # the last 64 KB, searched for sanitizer reports
        while True:
            chunk = proc.stdout.read1(4096)
            if not chunk:
                break
            text = decoder.decode(chunk).replace("\r\n", "\n")
            self.tasks.raw(text)
            tail = (tail + text)[-65536:]
            if collect and kept_size < 50_000_000:
                kept.append(text)
                kept_size += len(text)
        rest = decoder.decode(b"", final=True)
        if rest:
            self.tasks.raw(rest)
            kept.append(rest)
            tail += rest
        rc, peak = system.wait_with_usage(proc, proc.devkit_stats)
        timed_out.cancel()
        proc.stdout.close()
        took = time.perf_counter() - start
        self.proc = None
        self.tasks.raw("\n")
        self.tasks.log("──────────────────────────────")
        mem = f"  ·  peak memory {system.format_bytes(peak)}" if peak else ""
        if timed_out.fired:
            self.tasks.log(f"error: time limit exceeded: stopped after {limit:g} s")
            if self.show_hints:
                self.tasks.log(f"hint: {hints.TIME_LIMIT_HINT}")
            self.tasks.ui(lambda: (self.b_stop.setEnabled(False), self._set_status("error", "Time limit exceeded")))
            return None, "".join(kept)
        desc = toolchain.describe_exit(rc)
        self.tasks.log(f"✓ Finished in {took:.3f} s, {desc}{mem}" if rc == 0
                       else f"error: {desc} (after {took:.3f} s){mem}")
        if self.show_hints and rc not in (0, system.EXIT_CANCELLED):
            found = hints.runtime_hints(tail.splitlines())
            crash = hints.crash_hint(desc) if rc != 1 else None
            for h in found or ([crash] if crash else []):
                self.tasks.log(f"hint: {h}")
        state = "ok" if rc == 0 else "error"
        status = f"Finished in {toolchain.format_seconds(took)}" if rc == 0 else f"Finished: {desc}"
        self.tasks.ui(lambda: (self.b_stop.setEnabled(False), self._set_status(state, status)))
        return rc, "".join(kept)

    def _start_limit(self, proc: subprocess.Popen, limit: float) -> "_Limit":
        lim = _Limit(proc, limit)
        lim.start()
        return lim

    def _run_once(self, exe: Path, args: list[str], data: bytes, cwd: Path, limit: float,
                  env: dict | None) -> toolchain.RunResult:
        """Run the program quietly, its output kept (not shown), for tests and comparisons."""
        try:
            proc = self._popen(exe, args, cwd, env, measure=True, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError as exc:
            return toolchain.RunResult(None, str(exc), 0.0)
        self.proc = proc
        lim = self._start_limit(proc, limit)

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
        while True:
            chunk = proc.stdout.read1(65536)
            if not chunk:
                break
            if size < 20_000_000:                      # a runaway printer must not eat the memory
                chunks.append(chunk)
                size += len(chunk)
        rc, peak = system.wait_with_usage(proc, proc.devkit_stats)
        took = time.perf_counter() - start
        lim.cancel()
        proc.stdout.close()
        self.proc = None
        text = b"".join(chunks).decode("utf-8", errors="replace")
        return toolchain.RunResult(None if lim.fired else rc, text, took, peak, lim.fired)

    def _report_standalone(self, plan: Plan) -> None:
        size = plan.out.stat().st_size / 1024 if plan.out.exists() else 0
        self.tasks.log(f"✓ Standalone executable: {plan.out}  ({size:,.0f} KB)")
        self.tasks.log(toolchain.standalone_note(plan.opts.language))
        if system.IS_WINDOWS:
            self.tasks.log("note: Windows SmartScreen may warn about it on other PCs, because it is not signed.")
        out = plan.out

        def done():
            self.last_output = out
            self.b_show.show()
            self._set_status("ok", f"Made {out.name}")
        self.tasks.ui(done)

    def _run_check(self, plan: Plan, args: list[str], stdin_text: str, expected: str, limit: float = 0,
                   env: dict | None = None, io: toolchain.FileIO = toolchain.FileIO()) -> None:
        sample_in, sample_out = toolchain.sample_files(plan.file)
        if not stdin_text and sample_in and sample_in.name != io.input:
            stdin_text = toolchain.clean_input(sample_in.read_text(encoding="utf-8", errors="replace"))
            self.tasks.log(f"Input from {sample_in.name}")
        if not expected:
            if not sample_out:
                self.tasks.log(f"error: nothing to compare with. Fill the Expected output box, or put "
                               f"{plan.file.stem}.out next to {plan.file.name}.")
                self.tasks.ui(lambda: self._set_status("error", "No expected output"))
                return
            expected = sample_out.read_text(encoding="utf-8", errors="replace")
            self.tasks.log(f"Expected output from {sample_out.name}")
        folder = self._io_folder(plan, io, stdin_text.encode("utf-8") if stdin_text else None)
        if folder is None:
            return
        rc, got = self._run_captured(plan.out, args, stdin_text, folder, collect=True, limit=limit, env=env)
        written = self._output_file(io, folder)
        if written is not None:
            got = written                             # the answer is in the file, not on the screen
        if rc is None:
            self.tasks.ui(lambda: self.hud.show_message("Time Limit Exceeded" if limit else "Did Not Run", "error"))
            return
        same, why = toolchain.compare_output(got, expected)
        if same and rc == 0:
            self.tasks.log(f"✓ Accepted: {why}")
            self.tasks.ui(lambda: (self._set_status("ok", "Accepted: output matches"),
                                   self.hud.show_message("Accepted")))
        elif same:
            self.tasks.log(f"error: right output, but the program ended with {toolchain.describe_exit(rc)}")
            self.tasks.ui(lambda: (self._set_status("error", "Runtime error"), self.hud.show_message("Runtime Error", "error")))
        else:
            self.tasks.log(f"error: wrong answer, {why}")
            for line in toolchain.output_diff(got, expected):
                self.tasks.log(line)
            self.tasks.ui(lambda: (self._set_status("error", "Wrong answer"), self.hud.show_message("Wrong Answer", "error")))

    TEST_LIMIT_DEFAULT = 10.0

    def _run_tests(self, plan: Plan, args: list[str], limit: float, env: dict | None,
                   io: toolchain.FileIO = toolchain.FileIO()) -> None:
        """Every sample next to the file, each with a judge's verdict, then a summary."""
        samples = toolchain.find_samples(plan.file)
        stem = plan.file.stem
        if not samples:
            self.tasks.log(f"error: no samples found for {plan.file.name}. Put them next to it as {stem}.in + "
                           f"{stem}.out, {stem}.2.in + {stem}.2.out..., or in a tests/ folder as 1.in + 1.out...")
            self.tasks.ui(lambda: self._set_status("error", "No samples found"))
            return
        if not limit:
            limit = self.TEST_LIMIT_DEFAULT
            self.tasks.log(f"note: no time limit set, so each test stops after {limit:g} s.")
        if io:
            self.tasks.log(f"note: {plan.file.name} reads {io.input or 'stdin'} and writes {io.output or 'stdout'}: "
                           f"each sample is written to {io.input or 'stdin'} in "
                           f"{os.path.relpath(toolchain.io_folder(plan.file), plan.cwd)}.")
        n = len(samples)
        self.tasks.log(f"$ {system.format_cmd([plan.out.name, *args])}   on {n} sample{'s' * (n != 1)}, "
                       f"time limit {limit:g} s")
        self.tasks.log("──────────────────────────────")
        self.tasks.log(f"   #  {'test':<16}{'verdict':<22}{'time':>8}{'memory':>11}")
        self.tasks.ui(lambda: (self.b_stop.setEnabled(True), self._set_status("busy", f"Testing 0 of {n}...")))
        passed = done = 0
        slowest = 0.0
        for i, smp in enumerate(samples, start=1):
            if system.cancelled():
                break
            try:
                data = toolchain.clean_input_bytes(smp.input.read_bytes()) if smp.input else b""
                expected = smp.expected.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                self.tasks.log(f"error: {smp.name}: cannot read the sample: {exc}")
                continue
            folder, msg = toolchain.stage_input(io, plan.file, data) if io else (plan.cwd, "")
            if folder is None:
                folder = toolchain.io_folder(plan.file)  # an empty input: the program meets a missing file
            res = self._run_once(plan.out, args, data, folder, limit, env)
            if system.cancelled():
                break
            written = toolchain.read_output_file(io, folder)
            code, why = toolchain.verdict(replace(res, output=written) if written is not None else res, expected)
            done += 1
            passed += code == "AC"
            slowest = max(slowest, res.seconds)
            mark = "✓" if code == "AC" else "✗"
            mem = system.format_bytes(res.peak_bytes) if res.peak_bytes else ""
            self.tasks.log(f"{mark} {i:>2}  {smp.name:<16}{toolchain.VERDICT_TEXT[code]:<22}"
                           f"{toolchain.format_seconds(res.seconds):>8}{mem:>11}")
            if code != "AC":
                self.tasks.log(f"        {why}")
                if code == "WA":
                    for line in toolchain.output_diff(written if written is not None else res.output, expected, 3):
                        self.tasks.log(f"      {line}")
                if code == "RE":
                    for line in res.output.rstrip().splitlines()[-3:]:
                        self.tasks.log(f"        │ {line[:200]}")
                if self.show_hints:
                    extra = ([hints.TIME_LIMIT_HINT] if code == "TLE" else
                             hints.runtime_hints(res.output.splitlines(), 1) or
                             ([hints.crash_hint(why)] if code == "RE" and hints.crash_hint(why) else []))
                    for h in extra:
                        self.tasks.log(f"        hint: {h}")
            self.tasks.ui(lambda k=i: self._set_status("busy", f"Testing {k} of {n}..."))
        self.tasks.log("──────────────────────────────")
        if done < n:
            self.tasks.log(f"Stopped after {done} of {n} tests.")
            self.tasks.ui(lambda: self._set_status("error", f"Stopped: {passed} of {done} passed"))
            return
        if passed == n:
            self.tasks.log(f"✓ All {n} tests passed  ·  slowest {toolchain.format_seconds(slowest)}")
            self.tasks.ui(lambda: (self._set_status("ok", f"All {n} tests passed"),
                                   self.hud.show_message(f"All {n} Tests Passed")))
        else:
            self.tasks.log(f"error: {passed} of {n} tests passed")
            self.tasks.ui(lambda: (self._set_status("error", f"{passed} of {n} tests passed"),
                                   self.hud.show_message(f"{passed} of {n} Tests Passed", "error")))

    def _run_compare(self, plan: Plan, args: list[str], stdin_text: str, runs: int,
                     io: toolchain.FileIO = toolchain.FileIO()) -> None:
        """Build at -O0, -O2, -O3 and time each: what does the optimiser buy here?"""
        data = stdin_text.encode("utf-8")
        folder = self._io_folder(plan, io, data)
        if folder is None:
            return
        env = system.toolchain_env()
        rows: list[tuple[str, list[float], int]] = []
        levels = toolchain.compare_levels(plan.opts.language, plan.cmd[0])
        for level in levels:
            if system.cancelled():
                break
            opts = toolchain.compare_options(plan.opts, level)
            out = toolchain.compare_path(plan.file, level)
            sub = Plan(toolchain.build_command(plan.cmd[0], plan.sources, out, opts), out, plan.sources, opts,
                       plan.file)
            self.tasks.log(f"── {level} ──────────────────────────")
            if not self._build_if_needed(sub):
                rows.append((level, [], 0))
                if level == levels[0]:
                    return                            # it does not compile: the errors are above
                continue
            self.tasks.ui(lambda lv=level: (self.b_stop.setEnabled(True), self._set_status("busy", f"Timing {lv}...")))
            times: list[float] = []
            for _ in range(runs):
                if system.cancelled():
                    break
                res = self._run_once(out, args, data, folder, 0, env)
                if res.rc != 0:
                    self.tasks.log(f"error: {level}: {toolchain.describe_exit(res.rc) if res.rc is not None else 'did not start'}")
                    times = []
                    break
                times.append(res.seconds)
            if times:
                self.tasks.log(f"{len(times)} runs, median {toolchain.format_seconds(sorted(times)[len(times) // 2])}")
            rows.append((level, times, out.stat().st_size if out.exists() else 0))
        if system.cancelled():
            self.tasks.ui(lambda: self._set_status("error", "Comparison stopped"))
            return
        self.tasks.log("──────────────────────────────")
        for line in toolchain.compare_table(rows):
            self.tasks.log(line)
        timed = [(lv, t) for lv, t, _ in rows if t]
        if len(timed) >= 2 and rows[0][1]:
            import statistics
            best = min(timed, key=lambda r: statistics.median(r[1]))
            gain = statistics.median(rows[0][1]) / max(statistics.median(best[1]), 1e-9)
            self.tasks.log(f"✓ Fastest: {best[0]}, {gain:.1f}x the speed of {rows[0][0]}")
            if max(statistics.median(t) for _, t in timed) < 0.005:
                self.tasks.log("note: every run takes under 5 ms, mostly starting the program. Give it a bigger "
                               "input (or a loop) to see what the optimiser changes.")
            self.tasks.ui(lambda: (self._set_status("ok", f"Fastest: {best[0]} ({gain:.1f}x)"),
                                   self.hud.show_message(f"{best[0]} is {gain:.1f}x faster")))
        else:
            self.tasks.ui(lambda: self._set_status("error", "Comparison failed"))

    def _run_bench(self, plan: Plan, args: list[str], stdin_text: str, runs: int,
                   io: toolchain.FileIO = toolchain.FileIO()) -> None:
        data = stdin_text.encode("utf-8")
        folder = self._io_folder(plan, io, data)
        if folder is None:
            return
        self.tasks.log(f"$ {system.format_cmd([plan.out.name, *args])}   × {runs}, output hidden")
        self.tasks.ui(lambda: (self.b_stop.setEnabled(True), self._set_status("busy", "Benchmarking...")))
        times: list[float] = []
        for i in range(1, runs + 1):
            if system.cancelled():
                break
            try:
                proc = self._popen(plan.out, args, folder, stdin=subprocess.PIPE,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as exc:
                self.tasks.log(f"error: could not start the program: {exc}")
                return
            self.proc = proc
            start = time.perf_counter()
            try:
                proc.communicate(data)
            except OSError:
                proc.wait()
            took = time.perf_counter() - start
            self.proc = None
            if proc.returncode != 0:
                if system.cancelled():                # stopped by you
                    break
                self.tasks.log(f"error: run {i} failed, {toolchain.describe_exit(proc.returncode)}")
                self.tasks.ui(lambda: self._set_status("error", "A run failed"))
                return
            times.append(took)
            self.tasks.log(f"  run {i:>3}: {took * 1000:9.2f} ms")
        if not times:
            self.tasks.ui(lambda: self._set_status("error", "Benchmark stopped"))
            return
        summary = toolchain.timing_summary(times)
        self.tasks.log(f"✓ {len(times)} runs: {summary}")
        self.tasks.ui(lambda: self._set_status("ok", summary))

    def _run_debugger(self, plan: Plan, args: list[str]) -> None:
        debugger = toolchain.find_debugger()
        if not debugger:
            self.tasks.log("error: no debugger found. Install GDB from the Classic pack in the setup app"
                           + (" (or the Xcode tools for LLDB)." if system.IS_MAC else "."))
            self.tasks.ui(lambda: self._set_status("error", "No debugger found"))
            return
        cmd = toolchain.debugger_command(debugger, plan.out, args)
        try:
            if system.IS_WINDOWS:
                script = plan.out.parent / (plan.out.stem + "-gdb.cmd")
                script.write_text(toolchain.windows_script(cmd), encoding="utf-8", newline="")
                subprocess.Popen(["cmd.exe", "/c", str(script)], cwd=plan.cwd, env=system.toolchain_env(),
                                 creationflags=system.CREATE_NEW_CONSOLE)
            else:
                system.open_terminal(system.format_cmd(cmd), plan.cwd)
        except (OSError, RuntimeError) as exc:
            self.tasks.log(f"error: could not open a terminal: {exc}")
            return
        self.tasks.log(f"Started {Path(debugger).name} on {plan.out.name} in a terminal. "
                       + toolchain.debugger_tip(plan.opts.language))
        self.tasks.ui(lambda: self._set_status("ok", "Debugger open in a terminal"))

    # ------------------------------------------------- new file, search
    def _show_assembly(self, plan: Plan) -> None:
        if not self._compile(plan):
            return
        try:
            lines = read_assembly(plan)
        except OSError as exc:
            self.tasks.log(f"error: cannot read {plan.out.name}: {exc}")
            return
        count = sum(1 for ln in lines if ln.startswith("        "))
        self.tasks.log("──────────────────────────────")
        for ln in lines:
            self.tasks.log(ln)
        self.tasks.log("──────────────────────────────")
        self.tasks.log(f"✓ {count} instructions at {plan.opts.optimisation}. Full file: {plan.out}")
        if plan.opts.optimisation == "-O0":
            self.tasks.log("note: -O0 keeps every variable in memory. Choose -O2 to see the code a real build runs.")
        self.tasks.ui(lambda: self._set_status("ok", f"Assembly: {count} instructions"))

    def _show_vectorisation(self, plan: Plan) -> None:
        if plan.opts.optimisation != self.opt.value():
            self.tasks.log(f"note: using {plan.opts.optimisation}: GCC vectorises loops from -O3 "
                           "(and only a few at -O2).")
        self.tasks.ui(lambda: (self.b_stop.setEnabled(True), self._set_status("busy", "Compiling...")))
        rc, seen = compile_plan(plan, lambda _line: None)
        if rc != 0:
            for ln in seen:
                if "error" in ln.lower():
                    self.tasks.log(ln)
            self.tasks.log("error: the file does not compile; fix it first (Build shows every message).")
            self.tasks.ui(lambda: (self._show_diagnostics(plan, seen), self._set_status("error", "Build failed")))
            return
        try:
            plan.out.unlink()
        except OSError:
            pass
        loops = codetools.vectorisation_report(seen, plan.file, plan.cwd)
        if not loops:
            self.tasks.log("No loop in this file reached the vectoriser (loops with a fixed, tiny count are "
                           "often unrolled instead).")
        for rep in loops:
            mark = "✓" if rep.vectorised else "✗"
            what = f"vectorised, {rep.detail}" if rep.vectorised else f"not vectorised: {codetools.explain_reason(rep.detail)}"
            self.tasks.log(f"{plan.file.name}:{rep.line}: {mark} {what}")
            self.tasks.log(f"    {rep.code}")
        done = sum(r.vectorised for r in loops)
        if loops:
            self.tasks.log("──────────────────────────────")
            self.tasks.log(f"✓ {done} of {len(loops)} loops vectorised.")
            self.tasks.log("note: a float or double sum that is \"vectorised\" may still add one number at a time, "
                           "to keep the order of the additions. Several separate sums make it really parallel.")
        self.tasks.ui(lambda: self._set_status("ok", f"{done} of {len(loops)} loops vectorised"))

    def _target_folder(self) -> Path:
        if self.explorer.folder:
            return self.explorer.folder
        if self.file:
            return self.file.parent
        return Path.home()

    def new_file(self) -> None:
        folder = self._target_folder()
        got = ui.new_file_dialog(self, folder, templates.TEMPLATES, self._lang())
        if not got:
            return
        name, key = got
        try:
            files = templates.create(folder, name, key)
        except FileExistsError as exc:
            answer = QMessageBox.question(self, "New file", f"{Path(str(exc)).name} already exists. Replace it?")
            if answer != QMessageBox.StandardButton.Yes:
                return
            files = templates.create(folder, name, key, overwrite=True)
        except OSError as exc:
            self.console.write(f"error: could not create the file: {exc}")
            return
        self.set_file(files[0])
        if self.explorer.folder:
            self.explorer.refresh(on_done=lambda: self.explorer.select(files[0]))
        extra = ", ".join(p.name for p in files[1:])
        self.console.write(f"✓ Created {files[0].name}" + (f" (with {extra})" if extra else "") + ". Press F5 to run it.")

    def zoom_output(self, step: int) -> None:
        f = self.console.font()
        size = 10 if step == 0 else max(7, min(24, f.pointSize() + step))
        f.setPointSize(size)
        self.console.setFont(f)
        self.settings.set("output_size", size)
        self.save_soon()

    def _palette_items(self) -> list[dict]:
        items: list[dict] = []

        def add(title, run, detail="", icon=None):
            items.append({"title": title, "run": run, "detail": detail, "icon": icon})
        add(self.b_run.text().strip(), lambda: self.run(), "F5", "play")
        add("Build", self.build, "Ctrl+B", "hammer")
        add("Mini card", self.show_mini, "Ctrl+Shift+M", "mini")
        add("New file from a template...", self.new_file, "Ctrl+N", "doc.plus")
        add("Open file...", self.browse, "Ctrl+O", "doc")
        add("Open folder...", self.browse_folder, "Ctrl+Shift+O", "folder")
        if self.file:
            add("Edit in VS Code", self.edit_in_vscode, self.file.name, "doc")
            add("Save", self.save_file, "Ctrl+S", "doc")
            add("Find in the file", self.editor_panel.show_find, "Ctrl+F", "search")
            add("Replace in the file", self.editor_panel.show_replace, REPLACE_KEY, "replace")
            add("Go to line...", self.editor_panel.ask_line, "Ctrl+G", "search")
            add("Go to function...", self.go_to_function, "Ctrl+R", "function")
        mode_icons = {"tests": "list.check", "compare": "chart", "check": "checkmark.circle", "bench": "clock"}
        for key in toolchain.MODE_KEYS:
            add(f"Run mode: {toolchain.MODE_TEXT[key]}",
                lambda k=key: self.mode_box.setCurrentIndex(toolchain.MODE_KEYS.index(k)), "what F5 does",
                mode_icons.get(key, "terminal"))
        lang = self._lang()
        for std in toolchain.supported_standards(lang, self.gcc_major):
            add(f"Standard: {std}", lambda v=std: self.std.setCurrentText(v), LANG_LABEL[lang], "gear")
        for o in toolchain.OPTIMISATIONS:
            add(f"Optimisation: {o}", lambda v=o: (self.opt.set_value(v), self._update_preview()), "", "gear")
        for key, box in self.checks.items():
            if box.isEnabled():
                add(f"{'Turn off' if box.isChecked() else 'Turn on'}: {box.property('title')}",
                    lambda b=box: b.setChecked(not b.isChecked()), "option", "gear")
        for key, text in (("light", "Light"), ("dark", "Dark"), ("system", "Automatic")):
            add(f"Appearance: {text}", lambda k=key: ui.apply_theme(appearance=k), "", "appearance")
        for acc in ui.ACCENTS:
            add(f"Accent colour: {acc.capitalize()}", lambda a=acc: ui.apply_theme(accent=a), "", "appearance")
        add("Clear the output", self.console.clear, "", "terminal")
        add("Copy the output", lambda: ui.QApplication.clipboard().setText(self.console.toPlainText()), "", "terminal")
        add("Bigger output text", lambda: self.zoom_output(1), "Ctrl+=", "search")
        add("Smaller output text", lambda: self.zoom_output(-1), "Ctrl+-", "search")
        for r in self.settings.get("recent", []):
            p = Path(r)
            add(p.name, lambda path=p: self._open_recent(path), f"recent · {p.parent}", "clock")
        it = QTreeWidgetItemIterator(self.explorer.tree)
        root = self.explorer.folder
        prefix = str(root) + os.sep if root else None
        while it.value():
            item = it.value()
            path = Explorer._path(item)
            if path and not item.data(0, IS_DIR_ROLE):
                text = str(path)
                rel = text[len(prefix):] if prefix and text.startswith(prefix) else text
                items.append({"title": path.name, "detail": rel, "icon": item.icon(0),
                              "run": lambda pth=path: self.set_file(pth)})
            it += 1
        return items

    def _function_items(self) -> list[dict]:
        ed = self.editor_panel.editor
        return [{"title": f"{sig.name}({', '.join(sig.params)})", "detail": f"line {sig.line}  ·  {sig.returns}",
                 "icon": "function", "run": lambda n=sig.line: ed.go_to(n)} for sig in ed.file_signatures()]

    def go_to_function(self) -> None:
        """Ctrl+R: the functions of the file in the editor, searchable; Enter jumps there."""
        if not self.editor_panel.path:
            self.console.write("Open a file first: Ctrl+R lists the functions of the file in the editor.", "muted")
            return
        items = self._function_items()
        if not items:
            self.console.write(f"No function found in {self.editor_panel.path.name}.", "muted")
            return
        ui.CommandPalette(self, items, f"Go to a function in {self.editor_panel.path.name}").exec()

    def open_palette(self) -> None:
        ui.CommandPalette(self, self._palette_items(), "Search files, run modes, standards, options...").exec()

    def show_output(self) -> None:
        if self.last_output:
            system.open_folder(self.last_output.parent)

    def stop(self) -> None:
        """Stop the running program, and a build in progress, with any child processes."""
        stopped = False
        proc = self.proc
        if proc and proc.poll() is None:
            system.kill_tree(proc)
            stopped = True
        if self.tasks.busy:
            self.tasks.cancel()
            stopped = True
        if stopped:
            self.tasks.log("Stopped by you.")

    # ------------------------------------------------------------ mini card
    @property
    def in_mini(self) -> bool:
        return self.mini is not None and self.mini.active

    def _front(self) -> QWidget:
        """The window on screen, to put dialogs over."""
        return self.mini if self.in_mini else self

    def show_mini(self) -> None:
        """Swap the full window for the small card."""
        if self.in_mini:
            return
        unsaved = self.editor_panel.dirty
        if not self._confirm_leave():                 # the card has no editor to show unsaved text
            return
        if unsaved and self.file:
            self.editor_panel.load(self.editor_panel.path)   # "Don't save": show the disk version again
        if self.mini is None:
            self.mini = MiniCard(self)
        self.mini.open()
        self.hide()
        self.save_soon()

    def leave_mini(self) -> None:
        if not self.in_mini:
            return
        self.mini.give_back()
        self.show()
        ui.style_window(self)
        self.raise_()
        self.activateWindow()
        self.save_soon()

    # ------------------------------------------------------------ shared
    def _set_status(self, state: str, text: str) -> None:
        self._status_state = state
        self.status_dot.set(state)
        self.status_label.setText(text)

    def _on_busy(self, busy: bool, text: str) -> None:
        self.b_build.setEnabled(not busy)
        self.b_run.setEnabled(not busy)
        self.progress.setVisible(busy)
        if busy:
            self._set_status("busy", text)
        else:
            self.b_stop.setEnabled(False)
            if getattr(self, "_status_state", "") == "busy":   # the job set no result of its own
                self._set_status("missing", "Ready")

    def save_soon(self) -> None:
        self._save_timer.start()

    def _save(self) -> None:
        self._save_timer.stop()
        s = self.settings
        s.set("file", str(self.file) if self.file else None)
        s.set("folder", str(self.explorer.folder) if self.explorer.folder else None)
        s.set("language", self._lang())
        s.set("standards", self.std_by_lang)
        s.set("optimisation", self.opt.value())
        for key, box in self.checks.items():
            s.set(key, box.isChecked())
        for key, flags in self.flags_by_setting.items():
            s.set(key, flags)
        s.set("args", self.args.text())
        s.set("run_mode", self.mode())
        s.set("bench_runs", self.runs_box.value())
        s.set("time_limit", self.limit_box.value())
        s.set("more_options", self.more.expanded)
        s.set("mini", self.in_mini)
        if hasattr(self, "splitter") and all(self.splitter.sizes()):   # zeros: the window was never shown
            s.set("split", self.splitter.sizes())
        s.save()

    def changeEvent(self, event) -> None:
        # Back from VS Code: a main() may have been added or removed, rescan (only changed files are read).
        # Not more than once a second: closing a menu or a dialog also activates the window.
        if (event.type() == QEvent.Type.ActivationChange and self.isActiveWindow()
                and time.monotonic() - self.explorer.last_scan > 1.0):
            self.explorer.refresh()
        super().changeEvent(event)

    def closeEvent(self, event) -> None:
        if not self._confirm_leave():
            event.ignore()
            return
        self.stop()
        self._save()
        super().closeEvent(event)


def main() -> int:
    app = ui.create_app("C/C++ DevKit Launcher")
    window = LauncherWindow()
    names = [a for a in sys.argv[1:] if a != "--mini"]
    if names:                                     # launcher_app.py [--mini] <file or folder>
        target = Path(names[0]).expanduser()
        if target.is_dir():
            window.open_folder(target)
        elif target.is_file():
            window.set_file(target)
    if "--mini" in sys.argv[1:] or window.settings.get("mini", False):
        window.show_mini()
    else:
        window.show()
        ui.style_window(window)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
