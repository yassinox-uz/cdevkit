"""The mini card: a small window to keep beside VS Code, to build and run C and C++ files.

It is another view of the launcher, not a second runner. While the card is shown, the launcher
lends it its own widgets (Run, the standard, the run mode, the input box, the output) and takes
them back when the full window returns. So there is one set of options, one output and one way
of building, and nothing to keep in step."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMenu, QSizePolicy, QVBoxLayout, QWidget

from . import qt as ui
from . import toolchain

WIDTH, HEIGHT = 380, 520
MARGIN = 16                       # from the screen's edge, the first time
MAX_LISTED = 25                   # files of the folder offered in the menu


class MiniCard(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.active = False
        self._borrowed: list = []             # (widget, its layout, index, stretch)
        self.setWindowTitle("DevKit mini")
        self.setObjectName("minicard")
        self.setMinimumSize(340, 340)
        self.setAcceptDrops(True)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        self.b_file = ui.button("No file")
        self.b_file.setProperty("hasmenu", True)
        self.b_file.setToolTip("Choose the file to run (or drop one on the card)")
        self.file_menu = QMenu(self)
        self.file_menu.aboutToShow.connect(self._fill_files)
        self.b_file.setMenu(self.file_menu)
        self.b_file.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)   # long names are elided
        self._name = ""
        self.b_pin = ui.button("", tool=True, icon="pin")
        self.b_pin.setProperty("toggle", True)
        self.b_pin.setCheckable(True)
        self.b_pin.setChecked(bool(window.settings.get("mini_on_top", True)))
        self.b_pin.setToolTip("Keep the card on top of other windows")
        self.b_pin.toggled.connect(self._pin)
        self.b_full = ui.button("", window.leave_mini, tool=True, icon="expand")
        self.b_full.setToolTip("Back to the full launcher (Ctrl+Shift+M)")
        top = QHBoxLayout()
        top.setSpacing(4)
        top.addWidget(self.b_file, 1)
        top.addWidget(self.b_pin)
        top.addWidget(self.b_full)
        lay.addLayout(top)

        self.status_slot = self._slot(lay)
        self.actions_slot = self._slot(lay, QHBoxLayout)
        self.options_slot = self._slot(lay, QHBoxLayout)
        self.group = ui.Group()
        lay.addWidget(self.group)

        self.b_input = ui.button("Input", flat=True)
        self.b_input.setCheckable(True)
        self.b_input.setToolTip("Type what the program reads from stdin")
        self.b_input.toggled.connect(lambda _on: self._show_input())
        lay.addWidget(ui.row(self.b_input))
        self.input_slot = self._slot(lay)

        frame, out = ui.card()
        out.setContentsMargins(6, 6, 6, 6)
        self.output_slot = out
        lay.addWidget(frame, 1)

        window.mode_box.currentIndexChanged.connect(lambda _i: self._show_input())

        for key, slot in (("F5", window.run), ("Shift+F5", window.stop), ("Ctrl+B", window.build),
                          ("Ctrl+O", window.browse), ("Ctrl+Shift+M", window.leave_mini),
                          ("Ctrl+=", lambda: window.zoom_output(1)), ("Ctrl++", lambda: window.zoom_output(1)),
                          ("Ctrl+-", lambda: window.zoom_output(-1)), ("Ctrl+0", lambda: window.zoom_output(0))):
            QShortcut(QKeySequence(key), self, lambda s=slot: s())

    @staticmethod
    def _slot(parent: QVBoxLayout, kind=QVBoxLayout):
        layout = kind()
        layout.setSpacing(6)
        parent.addLayout(layout)
        return layout

    # ------------------------------------------------------------ borrowing
    def _borrow(self, widget: QWidget, target, stretch: int = 0) -> None:
        home = widget.parentWidget().layout()
        index = home.indexOf(widget)
        self._borrowed.append((widget, home, index, home.stretch(index)))
        target.addWidget(widget, stretch)
        widget.show()

    def open(self) -> None:
        """Take the launcher's widgets and show the card."""
        w = self.window
        if not self.active:
            self.active = True
            self._activity_width = w.activity.minimumWidth()
            w.activity.setMinimumWidth(0)
            w.activity.file.hide()                        # the file button already names it
            w.activity.sep.hide()
            self._borrow(w.activity, self.status_slot)
            self._borrow(w.b_build, self.actions_slot)
            self._borrow(w.b_run, self.actions_slot, 1)
            self._borrow(w.b_stop, self.actions_slot)
            self._borrow(w.std, self.options_slot)
            self._borrow(w.mode_box, self.options_slot, 1)
            self._borrow(w.switch_rows["run_on_save"], self.group._lay)
            self._borrow(w.stdin_box, self.input_slot)
            self._borrow(w.console, self.output_slot, 1)
            self.set_file(w.file)
            self.b_input.setChecked(bool(w.stdin_box.toPlainText()))
            self._show_input()
            self._place()
        self._apply_pin()
        self.show()
        ui.style_window(self)
        self.raise_()
        self.activateWindow()

    def give_back(self) -> None:
        """Return every widget to its place in the full window, and hide the card."""
        if not self.active:
            return
        self.remember()
        self.active = False
        w = self.window
        for widget, home, index, stretch in reversed(self._borrowed):   # reversed: the indexes stay right
            home.insertWidget(index, widget, stretch)
            widget.show()
        self._borrowed.clear()
        w.activity.setMinimumWidth(self._activity_width)
        w.activity.file.show()
        w.activity.sep.show()
        w._mode_changed()                                 # the rows decide again what is shown
        self.hide()

    # ------------------------------------------------------------ contents
    def set_file(self, path: Path | None) -> None:
        self._name = path.name if path else "Choose a file"
        self._elide()

    def _elide(self) -> None:
        room = max(60, self.b_file.width() - 48)          # padding and the menu arrow
        self.b_file.setText(self.b_file.fontMetrics().elidedText(self._name, Qt.TextElideMode.ElideMiddle, room))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.layout().activate()                          # the button has its new width
        self._elide()

    def _show_input(self) -> None:
        if not self.active:
            return
        wanted = self.window.mode() in ("here", "check", "bench", "compare")
        self.b_input.setVisible(wanted)
        self.window.stdin_box.setVisible(wanted and self.b_input.isChecked())

    def folder_sources(self) -> list[Path]:
        """The C and C++ files next to the current one."""
        if not self.window.file:
            return []
        kinds = (*toolchain.C_EXTENSIONS, *toolchain.CPP_EXTENSIONS)
        try:
            found = [p for p in self.window.file.parent.iterdir() if p.suffix.lower() in kinds and p.is_file()]
        except OSError:
            return []
        return sorted(found, key=lambda p: p.name.lower())[:MAX_LISTED]

    def _fill_files(self) -> None:
        w, menu = self.window, self.file_menu
        menu.clear()
        menu.addAction("Open file...\tCtrl+O", w.browse)
        if w.file:
            menu.addAction("Edit in VS Code", w.edit_in_vscode)
        here = self.folder_sources()
        if here:
            menu.addSection("In this folder")
            for p in here:
                action = menu.addAction(p.name, lambda path=p: w.set_file(path))
                action.setCheckable(True)
                action.setChecked(p == w.file)
        recent = [Path(r) for r in w.settings.get("recent", [])]
        recent = [p for p in recent if p not in here]
        if recent:
            menu.addSection("Recent")
            for p in recent:
                menu.addAction(f"{p.name}   ·   {p.parent.name}", lambda path=p: w._open_recent(path))

    # ------------------------------------------------------------ drag and drop
    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile()) if url.isLocalFile() else None
            if path and path.is_file() and toolchain.detect_language(path):
                self.window.set_file(path)
                event.acceptProposedAction()
                return

    # ------------------------------------------------------------ window
    def _pin(self, on: bool) -> None:
        self.window.settings.set("mini_on_top", on)
        self.window.save_soon()
        self._apply_pin()
        if self.active:
            self.show()                                   # changing the flags hides a window
            ui.style_window(self)

    def _apply_pin(self) -> None:
        on = self.b_pin.isChecked()
        if bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) != on:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)

    def _place(self) -> None:
        """Where the card was last time, else the top right corner, leaving VS Code the rest."""
        saved = self.window.settings.get("mini_geometry")
        if saved:
            rect = QRect(*[int(v) for v in saved])
            if any(s.availableGeometry().intersects(rect) for s in QApplication.screens()):
                self.setGeometry(rect)
                return
        screen = self.window.screen().availableGeometry()
        self.resize(WIDTH, min(HEIGHT, screen.height() - 2 * MARGIN))
        self.move(screen.right() - WIDTH - MARGIN, screen.top() + MARGIN + 24)

    def remember(self) -> None:
        g = self.geometry()
        self.window.settings.set("mini_geometry", [g.x(), g.y(), g.width(), g.height()])

    def closeEvent(self, event) -> None:  # noqa: N802
        """Closing the card closes the launcher, which opens as a card again next time."""
        self.remember()
        if self.window.close():
            event.accept()
        else:
            event.ignore()
