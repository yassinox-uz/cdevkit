"""Shared look and widgets for both apps, built on Qt (PySide6).

Qt draws natively and has real cross-thread signals, so the interface stays
responsive while installs and builds run in the background.
"""

from __future__ import annotations

import re
import sys
from collections import deque
from pathlib import Path
import threading
import traceback
from typing import Callable

from PySide6.QtCore import QEasingCurve, QMetaObject, QObject, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPen, QPixmap, QTextCharFormat, QTextCursor,
)
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QFrame, QGraphicsOpacityEffect,
    QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from . import system

# ------------------------------------------------------------------ palette
# Apple's system colours (macOS / iOS Human Interface Guidelines), one set per appearance.
# The names below are kept from 1.x (BG, SURFACE, TEXT...) so every module that reads
# ui.OK or ui.FAINT gets the colour of the current appearance.
PALETTES = {
    "dark": {
        "BG": "#1c1c1e", "SIDEBAR": "#232325", "SURFACE": "#2c2c2e", "SURFACE_2": "#3a3a3c", "FIELD": "#1f1f21",
        "BORDER": "#3d3d40", "SEPARATOR": "#38383a", "TEXT": "#f5f5f7", "MUTED": "#a1a1a6", "FAINT": "#6e6e73",
        "OK": "#30d158", "WARN": "#ff9f0a", "ERR": "#ff453a", "HOVER": "#353538", "PRESSED": "#444447",
        "SEG_BG": "#2a2a2c", "SEG_ON": "#5a5a5e", "SHADOW": "rgba(0, 0, 0, 0.5)", "CONSOLE": "#161618",
    },
    "light": {
        "BG": "#f5f5f7", "SIDEBAR": "#ebebef", "SURFACE": "#ffffff", "SURFACE_2": "#f2f2f4", "FIELD": "#ffffff",
        "BORDER": "#d2d2d7", "SEPARATOR": "#e5e5ea", "TEXT": "#1d1d1f", "MUTED": "#6e6e73", "FAINT": "#a1a1a6",
        "OK": "#28a745", "WARN": "#c77700", "ERR": "#e0342b", "HOVER": "#e8e8ed", "PRESSED": "#dcdce1",
        "SEG_BG": "#e3e3e8", "SEG_ON": "#ffffff", "SHADOW": "rgba(0, 0, 0, 0.12)", "CONSOLE": "#fbfbfd",
    },
}
# Accent colours: (dark appearance, light appearance), like System Settings > Appearance.
ACCENTS = {
    "blue": ("#0a84ff", "#007aff"), "purple": ("#bf5af2", "#9a45c8"), "pink": ("#ff375f", "#e5265a"),
    "red": ("#ff453a", "#e0342b"), "orange": ("#ff9f0a", "#e07c00"), "yellow": ("#ffd60a", "#c7a000"),
    "green": ("#30d158", "#28a745"), "graphite": ("#98989d", "#6e6e73"),
}
APPEARANCES = ("system", "light", "dark")

# Current values (rewritten by apply_theme).
BG = SIDEBAR = SURFACE = SURFACE_2 = FIELD = BORDER = SEPARATOR = TEXT = MUTED = FAINT = ""
OK = WARN = ERR = HOVER = PRESSED = SEG_BG = SEG_ON = SHADOW = CONSOLE = ""
ACCENT = ACCENT_HOVER = ACCENT_SOFT = ""
ACCENT_NAME = "blue"
DARK = True
FONT_FAMILY = ""            # chosen at start: SF Pro if installed, else the bundled Inter
DISPLAY_FAMILY = ""

# Tool tiles in the setup app: one hue each, drawn soft on the card.
TILE_HUES = {"toolchain": "#0a84ff", "build": "#bf5af2", "editor": "#64d2ff", "quality": "#30d158",
             "github": "#98989d", "docs": "#ff9f0a"}
TILE_COLORS: dict[str, tuple[str, str]] = {}

FONT_DIR = Path(__file__).resolve().parent / "fonts"


def _mix(a: str, b: str, t: float) -> str:
    """Colour a blended with colour b (t = share of b)."""
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                  round(ca.blue() + (cb.blue() - ca.blue()) * t)).name()


def _style(p: dict) -> str:
    acc, on_acc = p["ACCENT"], ("#1d1d1f" if p["ACCENT_NAME"] == "yellow" and not p["DARK"] else "#ffffff")
    img = p["IMG"]
    return f"""
QWidget {{ background: {p['BG']}; color: {p['TEXT']}; }}
QLabel {{ background: transparent; }}
QWidget#row, QWidget#toolbar {{ background: transparent; }}
QMainWindow, QDialog {{ background: {p['BG']}; }}
QWidget#sidebar {{ background: {p['SIDEBAR']}; border-right: 1px solid {p['SEPARATOR']}; }}
QWidget#sidebar QLabel {{ background: transparent; }}
QWidget#toolbar {{ background: transparent; }}
QFrame#card {{ background: {p['SURFACE']}; border: 1px solid {p['SEPARATOR']}; border-radius: 12px; }}
QFrame#card QLabel, QFrame#card QCheckBox, QFrame#card QWidget#row {{ background: transparent; }}
QFrame#divider {{ background: {p['SEPARATOR']}; max-height: 1px; min-height: 1px; border: none; }}
QFrame#vdivider {{ background: {p['BORDER']}; border: none; }}
QLabel[role="title"] {{ font-family: "{p['DISPLAY']}"; font-size: 20pt; font-weight: 700; }}
QLabel[role="heading"] {{ font-family: "{p['DISPLAY']}"; font-size: 13pt; font-weight: 600; }}
QLabel[role="muted"] {{ color: {p['MUTED']}; }}
QLabel[role="faint"] {{ color: {p['FAINT']}; }}
QLabel[role="caps"] {{ color: {p['MUTED']}; font-size: 8pt; font-weight: 600; letter-spacing: 0.6px; }}
QLabel[role="badge"] {{ color: {acc}; background: {p['ACCENT_SOFT']}; border-radius: 6px; padding: 2px 7px;
                        font-size: 8pt; font-weight: 700; letter-spacing: 0.6px; }}
QLabel[role="pill"] {{ background: {p['SURFACE_2']}; border-radius: 11px; padding: 3px 11px; font-weight: 500; }}
QLabel[role="hint"] {{ color: {p['MUTED']}; background: {p['ACCENT_SOFT']}; border-radius: 8px; padding: 7px 10px; }}

QPushButton {{ background: {p['SURFACE_2']}; border: 1px solid {p['BORDER']}; border-radius: 7px;
               padding: 5px 14px; color: {p['TEXT']}; font-weight: 500; min-height: 18px; }}
QPushButton:hover {{ background: {p['HOVER']}; }}
QPushButton:pressed {{ background: {p['PRESSED']}; }}
QPushButton:disabled {{ color: {p['FAINT']}; background: {p['SURFACE_2']}; border-color: {p['SEPARATOR']}; }}
QPushButton:focus {{ outline: none; }}
QPushButton[primary="true"] {{ background: {acc}; border-color: {acc}; color: {on_acc}; font-weight: 600; }}
QPushButton[primary="true"]:hover {{ background: {p['ACCENT_HOVER']}; border-color: {p['ACCENT_HOVER']}; }}
QPushButton[primary="true"]:disabled {{ background: {p['ACCENT_SOFT']}; border-color: transparent; color: {p['FAINT']}; }}
QPushButton[flat="true"] {{ background: transparent; border: none; color: {acc}; padding: 2px 8px; font-weight: 500; }}
QPushButton[flat="true"]:hover {{ color: {p['ACCENT_HOVER']}; }}
QPushButton[flat="true"]:disabled {{ color: {p['FAINT']}; }}
QPushButton[tool="true"] {{ background: transparent; border: none; border-radius: 7px; padding: 4px 8px; }}
QPushButton[tool="true"]:hover {{ background: {p['HOVER']}; }}
QPushButton::menu-indicator {{ image: url("{img}/chevron.png"); subcontrol-origin: padding; subcontrol-position: right center; right: 8px; width: 9px; height: 9px; }}
QPushButton[hasmenu="true"] {{ padding-right: 24px; }}
QPushButton#nav {{ text-align: left; border: none; background: transparent; color: {p['TEXT']};
                   padding: 7px 10px; border-radius: 7px; font-weight: 500; }}
QPushButton#nav:hover {{ background: {p['HOVER']}; }}
QPushButton#nav:checked {{ background: {p['ACCENT_SOFT']}; color: {acc}; font-weight: 600; }}

QWidget#segmented {{ background: {p['SEG_BG']}; border-radius: 8px; }}
QPushButton[seg="true"] {{ background: transparent; border: none; border-radius: 6px; padding: 4px 12px; margin: 2px;
                           color: {p['TEXT']}; font-weight: 500; min-height: 16px; }}
QPushButton[seg="true"]:hover {{ background: {p['HOVER'] if p['DARK'] else '#ececf0'}; }}
QPushButton[seg="true"]:checked {{ background: {p['SEG_ON']}; color: {p['TEXT']}; font-weight: 600;
                                   border: 1px solid {p['BORDER'] if not p['DARK'] else p['SEG_ON']}; }}

QLineEdit, QPlainTextEdit, QComboBox {{ background: {p['FIELD']}; border: 1px solid {p['BORDER']}; border-radius: 7px;
                                        padding: 5px 9px; selection-background-color: {acc}; selection-color: {on_acc}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 2px solid {p['ACCENT_RING']}; padding: 4px 8px; }}
QPlainTextEdit#console {{ background: {p['CONSOLE']}; border: none; border-radius: 0; padding: 4px 8px; }}
QPlainTextEdit#editor, QPlainTextEdit#editor:focus {{ background: {p['CONSOLE']}; border: none; border-radius: 0; padding: 0; }}
QComboBox {{ padding-right: 26px; }}
QComboBox::drop-down {{ border: none; width: 24px; subcontrol-origin: padding; subcontrol-position: center right; }}
QComboBox::down-arrow {{ image: url("{img}/updown.png"); width: 9px; height: 13px; }}
QComboBox QAbstractItemView {{ background: {p['SURFACE']}; border: 1px solid {p['BORDER']}; border-radius: 8px; outline: none;
                               padding: 4px; selection-background-color: {acc}; selection-color: {on_acc}; }}

QSpinBox {{ background: {p['FIELD']}; border: 1px solid {p['BORDER']}; border-radius: 7px; padding: 4px 8px; }}
QSpinBox::up-button, QSpinBox::down-button {{ border: none; background: transparent; width: 16px; }}
QSpinBox::up-arrow {{ image: url("{img}/up.png"); width: 8px; height: 5px; }}
QSpinBox::down-arrow {{ image: url("{img}/down.png"); width: 8px; height: 5px; }}

QCheckBox {{ spacing: 10px; background: transparent; padding: 2px 0; }}
QCheckBox::indicator {{ width: 30px; height: 18px; }}
QCheckBox::indicator:unchecked {{ image: url("{img}/switch_off.png"); }}
QCheckBox::indicator:unchecked:hover {{ image: url("{img}/switch_off_hover.png"); }}
QCheckBox::indicator:checked {{ image: url("{img}/switch_on.png"); }}
QCheckBox::indicator:checked:hover {{ image: url("{img}/switch_on_hover.png"); }}
QCheckBox::indicator:disabled {{ image: url("{img}/switch_disabled.png"); }}
QCheckBox:disabled {{ color: {p['FAINT']}; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 11px; margin: 3px 2px; }}
QScrollBar::handle:vertical {{ background: {p['SCROLL']}; border-radius: 3px; min-height: 30px; margin: 0 2px; }}
QScrollBar::handle:vertical:hover {{ background: {p['SCROLL_HOVER']}; margin: 0 1px; border-radius: 4px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QScrollBar:horizontal {{ height: 0; }}
QSplitter::handle {{ background: transparent; }}

QTreeWidget#explorer, QListWidget#palette {{ background: transparent; border: none; outline: none; show-decoration-selected: 0; }}
QTreeWidget#explorer::item {{ padding: 3px 2px; border-radius: 6px; }}
QTreeWidget#explorer::item:hover {{ background: {p['HOVER']}; }}
QTreeWidget#explorer::item:selected {{ background: {acc}; color: {on_acc}; }}
QTreeWidget#explorer::branch, QTreeWidget#explorer::branch:selected {{ background: transparent; }}
QTreeWidget#explorer::branch:has-children:closed {{ image: url("{img}/branch_closed.png"); }}
QTreeWidget#explorer::branch:has-children:open {{ image: url("{img}/branch_open.png"); }}
QListWidget#palette::item {{ padding: 7px 10px; border-radius: 7px; }}
QListWidget#palette::item:selected {{ background: {acc}; color: {on_acc}; }}
QMenu {{ background: {p['SURFACE']}; border: 1px solid {p['BORDER']}; border-radius: 9px; padding: 5px; }}
QMenu::item {{ padding: 5px 22px 5px 12px; border-radius: 5px; }}
QMenu::item:selected {{ background: {acc}; color: {on_acc}; }}
QMenu::item:disabled {{ color: {p['FAINT']}; }}
QMenu::separator {{ height: 1px; background: {p['SEPARATOR']}; margin: 4px 8px; }}
QMenu::indicator {{ width: 12px; height: 12px; left: 4px; }}
QMenu::indicator:checked {{ image: url("{img}/check.png"); }}

QProgressBar {{ background: {p['SURFACE_2']}; border: none; border-radius: 2px; max-height: 4px; }}
QProgressBar::chunk {{ background: {acc}; border-radius: 2px; }}
QToolTip {{ background: {p['SURFACE']}; color: {p['TEXT']}; border: 1px solid {p['BORDER']}; border-radius: 6px; padding: 5px 8px; }}
QFrame#palettebox {{ background: {p['SURFACE']}; border: 1px solid {p['BORDER']}; border-radius: 14px; }}
QFrame#group {{ background: {p['SURFACE']}; border: 1px solid {p['SEPARATOR']}; border-radius: 10px; }}
QFrame#group QLabel, QFrame#group QCheckBox, QFrame#group QWidget#grouprow, QFrame#group QWidget#row {{ background: transparent; }}
QWidget#grouprow:hover {{ background: transparent; }}
QFrame#hairline {{ background: {p['SEPARATOR']}; border: none; min-height: 1px; max-height: 1px; }}
QLabel[role="rowtitle"] {{ font-weight: 500; }}
QLabel[role="rowdetail"] {{ color: {p['FAINT']}; font-size: 8pt; }}
QLabel[role="section"] {{ color: {p['MUTED']}; font-size: 8pt; font-weight: 600; letter-spacing: 0.6px; padding-left: 12px; }}
QFrame#activity {{ background: {p['SURFACE']}; border: 1px solid {p['SEPARATOR']}; border-radius: 10px; }}
QFrame#activity QLabel, QFrame#activity QWidget {{ background: transparent; }}
QFrame#activity QProgressBar {{ background: {p['SURFACE_2']}; }}
QLabel[role="activityfile"] {{ font-weight: 600; }}
QFrame#hud {{ background: {p['HUD']}; border: 1px solid {p['BORDER']}; border-radius: 14px; }}
QFrame#hud QLabel {{ background: transparent; color: {p['HUD_TEXT']}; font-weight: 600; font-size: 11pt; }}
QLabel[role="statusline"] {{ color: {p['FAINT']}; font-size: 8pt; padding: 2px 4px 0 2px; }}
QFrame#sighelp {{ background: {p['SURFACE']}; border: 1px solid {p['BORDER']}; border-radius: 8px; }}
QFrame#sighelp QLabel {{ background: transparent; color: {p['TEXT']}; }}
QListView#completer {{ background: {p['SURFACE']}; border: 1px solid {p['BORDER']}; border-radius: 8px; padding: 3px;
                       outline: none; selection-background-color: {acc}; selection-color: {on_acc}; }}
QPushButton[toggle="true"] {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 2px 7px;
                              color: {p['MUTED']}; font-weight: 600; min-height: 16px; }}
QPushButton[toggle="true"]:checked {{ background: {p['ACCENT_SOFT']}; color: {acc}; border-color: {p['ACCENT_SOFT']}; }}
QLineEdit#palettefield {{ background: transparent; border: none; font-size: 15pt; padding: 6px 4px; }}
QLineEdit#palettefield:focus {{ border: none; padding: 6px 4px; }}
"""


def _draw_images(folder: Path, p: dict) -> None:
    """Switches, chevrons and checks for the style sheet, drawn at 2x for sharp HiDPI."""
    folder.mkdir(parents=True, exist_ok=True)
    s = 2

    def save(name: str, w: int, h: int, paint) -> None:
        pix = QPixmap(w * s, h * s)
        pix.fill(Qt.GlobalColor.transparent)
        pix.setDevicePixelRatio(s)
        q = QPainter(pix)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint(q)
        q.end()
        pix.save(str(folder / name))

    def switch(on: bool, hover: bool = False, disabled: bool = False):
        def paint(q: QPainter):
            track = QColor(p["ACCENT"] if on else (p["SEG_ON"] if p["DARK"] else "#d9d9de"))
            if hover:
                track = track.lighter(112) if p["DARK"] or on else track.darker(106)
            if disabled:
                track.setAlphaF(0.4)
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(track)
            q.drawRoundedRect(QRectF(0, 0, 30, 18), 9, 9)
            q.setBrush(QColor(0, 0, 0, 40))
            x = 13.5 if on else 1.5
            q.drawEllipse(QRectF(x, 2.0, 15, 15))
            q.setBrush(QColor("#ffffff") if not disabled else QColor(255, 255, 255, 170))
            q.drawEllipse(QRectF(x, 1.5, 15, 15))
        return paint

    save("switch_off.png", 30, 18, switch(False))
    save("switch_off_hover.png", 30, 18, switch(False, True))
    save("switch_on.png", 30, 18, switch(True))
    save("switch_on_hover.png", 30, 18, switch(True, True))
    save("switch_disabled.png", 30, 18, switch(False, disabled=True))

    def stroke(color: str, width: float = 1.6) -> QPen:
        pen = QPen(QColor(color), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return pen

    def poly(points, color, width=1.6):
        def paint(q: QPainter):
            q.setPen(stroke(color, width))
            path = QPainterPath()
            path.moveTo(*points[0])
            for pt in points[1:]:
                path.lineTo(*pt)
            q.drawPath(path)
        return paint

    save("chevron.png", 9, 9, poly([(1.5, 3), (4.5, 6), (7.5, 3)], p["MUTED"]))
    save("up.png", 8, 5, poly([(1, 4), (4, 1), (7, 4)], p["MUTED"], 1.4))
    save("down.png", 8, 5, poly([(1, 1), (4, 4), (7, 1)], p["MUTED"], 1.4))
    save("branch_closed.png", 10, 10, poly([(3.5, 2), (6.5, 5), (3.5, 8)], p["FAINT"]))
    save("branch_open.png", 10, 10, poly([(2, 3.5), (5, 6.5), (8, 3.5)], p["FAINT"]))
    save("check.png", 12, 12, poly([(2, 6.5), (5, 9.5), (10, 2.5)], p["ACCENT"], 1.8))

    def updown(q: QPainter):
        q.setPen(stroke(p["MUTED"], 1.4))
        for pts in (((1.5, 5), (4.5, 2), (7.5, 5)), ((1.5, 8), (4.5, 11), (7.5, 8))):
            path = QPainterPath()
            path.moveTo(*pts[0])
            for pt in pts[1:]:
                path.lineTo(*pt)
            q.drawPath(path)
    save("updown.png", 9, 13, updown)


def _system_is_dark() -> bool:
    try:
        from PySide6.QtGui import QGuiApplication
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except Exception:  # noqa: BLE001  (Qt older than 6.5: keep the dark look of 1.x)
        return True


def appearance_settings() -> "system.Settings":
    return system.Settings("appearance")


class _ThemeSignal(QObject):
    changed = Signal()


theme_events = _ThemeSignal()


def apply_theme(appearance: str | None = None, accent: str | None = None) -> None:
    """Switch both colours and the style sheet. Saved, and shared by the setup app and the launcher."""
    global DARK, ACCENT, ACCENT_HOVER, ACCENT_SOFT, ACCENT_NAME, TILE_COLORS
    prefs = appearance_settings()
    appearance = appearance or prefs.get("appearance", "system")
    accent = accent or prefs.get("accent", "blue")
    if appearance not in APPEARANCES:
        appearance = "system"
    if accent not in ACCENTS:
        accent = "blue"
    prefs.set("appearance", appearance)
    prefs.set("accent", accent)
    prefs.save()
    DARK = _system_is_dark() if appearance == "system" else appearance == "dark"
    p = dict(PALETTES["dark" if DARK else "light"])
    acc = ACCENTS[accent][0 if DARK else 1]
    p.update(ACCENT=acc, ACCENT_NAME=accent, DARK=DARK,
             ACCENT_HOVER=_mix(acc, "#ffffff" if DARK else "#000000", 0.12),
             ACCENT_SOFT=_mix(p["SURFACE"], acc, 0.18 if DARK else 0.12),
             ACCENT_RING=_mix(p["SURFACE"], acc, 0.55),
             SCROLL=_mix(p["BG"], p["TEXT"], 0.22), SCROLL_HOVER=_mix(p["BG"], p["TEXT"], 0.38),
             DISPLAY=DISPLAY_FAMILY or FONT_FAMILY or "sans-serif",
             HUD="#3a3a3c" if DARK else "#ffffff",
             HUD_TEXT=p["TEXT"])
    folder = system.APP_DIR / "theme" / f"{'dark' if DARK else 'light'}-{accent}"
    try:
        if not (folder / "updown.png").exists():
            _draw_images(folder, p)
    except Exception:  # noqa: BLE001  (no images: Qt falls back to its own indicators)
        pass
    p["IMG"] = folder.as_posix()
    g = globals()
    for key in ("BG", "SIDEBAR", "SURFACE", "SURFACE_2", "FIELD", "BORDER", "SEPARATOR", "TEXT", "MUTED", "FAINT",
                "OK", "WARN", "ERR", "HOVER", "PRESSED", "SEG_BG", "SEG_ON", "SHADOW", "CONSOLE"):
        g[key] = p[key]
    ACCENT, ACCENT_HOVER, ACCENT_SOFT, ACCENT_NAME = p["ACCENT"], p["ACCENT_HOVER"], p["ACCENT_SOFT"], accent
    TILE_COLORS = {k: (_mix(p["SURFACE"], hue, 0.2 if DARK else 0.14), _mix(hue, p["TEXT"], 0.15 if DARK else 0.25))
                   for k, hue in TILE_HUES.items()}
    _icons.clear()
    app = QApplication.instance()
    if app:
        app.setStyleSheet(_style(p))
        for w in app.topLevelWidgets():
            style_window(w)
    theme_events.changed.emit()


def _load_fonts() -> None:
    """Pick the interface font: Apple's SF Pro when it is installed (macOS, or added by hand
    elsewhere), otherwise Inter, the free font closest to it, shipped in devkit/fonts."""
    global FONT_FAMILY, DISPLAY_FAMILY
    for f in sorted(FONT_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    choice = appearance_settings().get("font", "auto")
    available = set(QFontDatabase.families())
    apple_text = next((f for f in ("SF Pro Text", "SF Pro", ".AppleSystemUIFont", "SF Pro Display") if f in available), None)
    if system.IS_MAC and not apple_text:
        apple_text = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()
    order = {
        "auto": [apple_text, "Inter"],
        "inter": ["Inter"],
        "system": ["Segoe UI Variable Text", "Segoe UI", "Cantarell", "Ubuntu", apple_text],
    }.get(choice, [apple_text, "Inter"])
    FONT_FAMILY = next((f for f in order if f and f in available or (f and f == apple_text)), "") or ""
    if FONT_FAMILY in ("SF Pro Text", "SF Pro") and "SF Pro Display" in available:
        DISPLAY_FAMILY = "SF Pro Display"
    elif FONT_FAMILY == "Inter" and "Inter Display" in available:
        DISPLAY_FAMILY = "Inter Display"
    else:
        DISPLAY_FAMILY = FONT_FAMILY


def _pick(families: list[str]) -> str | None:
    available = set(QFontDatabase.families())
    return next((f for f in families if f in available), None)


def mono_font(size: int = 10) -> QFont:
    family = _pick(["SF Mono", "JetBrains Mono", "Cascadia Mono", "Consolas", "Menlo", "DejaVu Sans Mono"])
    font = QFont(family) if family else QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setPointSize(size)
    return font


def create_app(title: str) -> QApplication:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(title)
    app.setStyle("Fusion")
    _load_fonts()
    font = QFont(FONT_FAMILY) if FONT_FAMILY else app.font()
    font.setPointSizeF(10 if not system.IS_MAC else 13)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)   # Apple-like smooth shapes
    app.setFont(font)
    apply_theme()
    try:                                            # follow the system when appearance is "system"
        app.styleHints().colorSchemeChanged.connect(
            lambda *_: apply_theme() if appearance_settings().get("appearance", "system") == "system" else None)
    except AttributeError:
        pass
    _install_crash_handler()
    return app


def style_window(w: QWidget) -> None:
    """Windows 10/11: a title bar that matches the appearance, rounded corners on Windows 11."""
    if not system.IS_WINDOWS or not w.isWindow():
        return
    try:
        import ctypes
        hwnd = int(w.winId())
        dwm = ctypes.windll.dwmapi
        dark = ctypes.c_int(1 if DARK else 0)
        for attr in (20, 19):                       # DWMWA_USE_IMMERSIVE_DARK_MODE (new id, then old id)
            if dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark), ctypes.sizeof(dark)) == 0:
                break
        corner = ctypes.c_int(2)                    # DWMWA_WINDOW_CORNER_PREFERENCE = round
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
        c = QColor(BG)
        caption = ctypes.c_int(c.red() | (c.green() << 8) | (c.blue() << 16))
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))   # caption colour
    except Exception:  # noqa: BLE001  (older Windows: keep the default title bar)
        pass


def appearance_menu(parent: QWidget) -> "QMenu":
    """Appearance, accent colour and font: one menu, used by both apps."""
    from PySide6.QtGui import QActionGroup
    from PySide6.QtWidgets import QMenu
    prefs = appearance_settings()
    menu = QMenu(parent)
    menu.addSection("Appearance")
    group = QActionGroup(menu)
    for key, text in (("system", "Automatic (follow the system)"), ("light", "Light"), ("dark", "Dark")):
        a = menu.addAction(text)
        a.setCheckable(True)
        a.setChecked(prefs.get("appearance", "system") == key)
        group.addAction(a)
        a.triggered.connect(lambda _=False, k=key: apply_theme(appearance=k))
    menu.addSeparator()
    accents = menu.addMenu("Accent colour")
    agroup = QActionGroup(accents)
    for key, (dark, light) in ACCENTS.items():
        pix = QPixmap(28, 28)
        pix.fill(Qt.GlobalColor.transparent)
        q = QPainter(pix)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setPen(Qt.PenStyle.NoPen)
        q.setBrush(QColor(dark if DARK else light))
        q.drawEllipse(QRectF(3, 3, 22, 22))
        q.end()
        a = accents.addAction(QIcon(pix), key.capitalize())
        a.setCheckable(True)
        a.setChecked(prefs.get("accent", "blue") == key)
        agroup.addAction(a)
        a.triggered.connect(lambda _=False, k=key: apply_theme(accent=k))
    fonts = menu.addMenu("Font")
    fgroup = QActionGroup(fonts)
    for key, text in (("auto", "SF Pro if installed, else Inter"), ("inter", "Inter (bundled)"), ("system", "System font")):
        a = fonts.addAction(text)
        a.setCheckable(True)
        a.setChecked(prefs.get("font", "auto") == key)
        fgroup.addAction(a)

        def set_font(_=False, k=key):
            prefs.set("font", k)
            prefs.save()
            _load_fonts()
            f = QFont(FONT_FAMILY) if FONT_FAMILY else QApplication.font()
            f.setPointSizeF(QApplication.font().pointSizeF())
            QApplication.setFont(f)
            apply_theme()
        a.triggered.connect(set_font)
    menu.addSeparator()
    info = menu.addAction(f"Interface font: {FONT_FAMILY or 'default'}")
    info.setEnabled(False)
    return menu


def _install_crash_handler() -> None:
    def handler(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        log_file = system.APP_DIR / "crash.log"
        try:
            system.APP_DIR.mkdir(parents=True, exist_ok=True)
            log_file.write_text(text, encoding="utf-8")
        except OSError:
            pass
        print(text, file=sys.stderr)
        if QApplication.instance():
            QMessageBox.critical(None, "C/C++ DevKit", f"Something went wrong. Details saved to:\n{log_file}")
    sys.excepthook = handler


# ------------------------------------------------------------------ widgets
def label(text: str = "", role: str | None = None, wrap: bool = False) -> QLabel:
    lbl = QLabel(text)
    if role:
        lbl.setProperty("role", role)
    lbl.setWordWrap(wrap)
    return lbl


def button(text: str, on_click=None, primary: bool = False, flat: bool = False, icon: str | None = None,
           tool: bool = False) -> QPushButton:
    b = QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if primary:
        b.setProperty("primary", True)
    if flat:
        b.setProperty("flat", True)
    if tool:
        b.setProperty("tool", True)
    if icon:
        set_symbol(b, icon, on_accent=primary)
        if text:
            b.setText(" " + text)                     # Qt puts no gap between the icon and the text
    if on_click:
        b.clicked.connect(lambda _checked=False: on_click())
    return b


def card() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 14, 18, 14)
    layout.setSpacing(8)
    return frame, layout


def divider() -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    return line


def divider_v() -> QFrame:
    """A thin vertical separator for toolbars."""
    line = QFrame()
    line.setObjectName("vdivider")
    line.setFixedSize(1, 20)
    return line


def row(*widgets, spacing: int = 8, stretch_end: bool = True) -> QWidget:
    w = QWidget()
    w.setObjectName("row")
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(spacing)
    for item in widgets:
        if item == "stretch":
            lay.addStretch(1)
        else:
            lay.addWidget(item)
    if stretch_end:
        lay.addStretch(1)
    return w


class Dot(QLabel):
    """A small status light. Colours are read when drawn, so they follow the appearance."""

    def __init__(self, state: str = "missing"):
        super().__init__("●")
        self.setFixedWidth(14)
        self._state = state
        self.set(state)
        theme_events.changed.connect(lambda: self.set(self._state))

    def set(self, state: str) -> None:
        self._state = state
        colors = {"ok": OK, "missing": FAINT, "warn": WARN, "error": ERR, "busy": ACCENT}
        self.setStyleSheet(f"color: {colors.get(state, FAINT)}; background: transparent; font-size: 9pt;")


def tile(letters: str, category: str, size: int = 34) -> QLabel:
    """Square two-letter monogram: a neutral stand-in for each tool's icon."""
    bg, fg = TILE_COLORS.get(category, (SURFACE_2, TEXT))
    lbl = QLabel(letters)
    lbl.setFixedSize(size, size)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(f"background: {bg}; color: {fg}; border-radius: 9px; font-weight: 700; font-size: 9pt;")

    def restyle():
        b2, f2 = TILE_COLORS.get(category, (SURFACE_2, TEXT))
        lbl.setStyleSheet(f"background: {b2}; color: {f2}; border-radius: 9px; font-weight: 700; font-size: 9pt;")
    theme_events.changed.connect(restyle)
    return lbl


# Explorer icons, in the spirit of VS Code's file icons: (badge text, colour).
FILE_BADGES = {
    "c": ("C", "#5c9ce6"),
    "cpp": ("C++", "#a77bf0"),
    "d": ("D", "#e0604c"),
    "header": ("H", "#c08ee8"),
}
_icons: dict[tuple[str, bool], QIcon] = {}


def file_icon(kind: str, runnable: bool = False) -> QIcon:
    """Icon for an explorer row: a coloured badge for C, C++, D and headers, a folder or a
    plain page otherwise. Files that define main() get a green dot in the corner."""
    key = (kind, runnable)
    if key in _icons:
        return _icons[key]
    scale = 2                                         # drawn at 2x so it stays sharp on HiDPI screens
    size = 18
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    p.scale(scale, scale)
    if kind == "dir":
        path = QPainterPath()
        path.moveTo(1.5, 4.5)
        path.lineTo(7, 4.5)
        path.lineTo(8.5, 6)
        path.lineTo(16.5, 6)
        path.lineTo(16.5, 15)
        path.lineTo(1.5, 15)
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#5ac8fa" if not DARK else "#64d2ff"))   # Finder's blue folder
        p.drawPath(path)
    elif kind in FILE_BADGES:
        text, color = FILE_BADGES[kind]
        font = QFont()
        font.setBold(True)
        font.setPixelSize(13)
        p.setFont(font)
        p.setPen(QColor(color))
        if text == "C++":                             # a big C with a small ++ above, as VS Code draws it
            p.drawText(QRectF(-2, 1, 13, size), Qt.AlignmentFlag.AlignCenter, "C")
            font.setPixelSize(8)
            p.setFont(font)
            p.drawText(QRectF(9, 0, 9, 10), Qt.AlignmentFlag.AlignCenter, "++")
        else:
            p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, text)
    else:
        p.setPen(QPen(QColor(FAINT), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(4, 2, 10, 14), 1.5, 1.5)
        for y in (6.5, 9.5, 12.5):
            p.drawLine(6.5, y, 11.5, y)
    if runnable:
        p.setPen(QPen(QColor(SURFACE), 1.5))
        p.setBrush(QColor(OK))
        p.drawEllipse(QRectF(10.5, 10.5, 7.5, 7.5))
    p.end()
    icon = QIcon(pix)
    _icons[key] = icon
    return icon


# ------------------------------------------------------------- symbols
def symbol(name: str, color: str | None = None, size: int = 16) -> QIcon:
    """Small line icons in the spirit of Apple's SF Symbols, drawn with QPainter at 3x."""
    s = 3
    pix = QPixmap(size * s, size * s)
    pix.fill(Qt.GlobalColor.transparent)
    pix.setDevicePixelRatio(s)
    q = QPainter(pix)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(color or TEXT)
    pen = QPen(c, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    q.setPen(pen)
    q.setBrush(Qt.BrushStyle.NoBrush)
    k = size / 16.0
    q.scale(k, k)

    def path(*pts, close=False):
        pp = QPainterPath()
        pp.moveTo(*pts[0])
        for pt in pts[1:]:
            pp.lineTo(*pt)
        if close:
            pp.closeSubpath()
        return pp

    if name == "play":
        q.setBrush(c)
        q.drawPath(path((4.5, 2.8), (13, 8), (4.5, 13.2), close=True))
    elif name == "stop":
        q.setBrush(c)
        q.drawRoundedRect(QRectF(3.5, 3.5, 9, 9), 2, 2)
    elif name == "hammer":
        q.drawPath(path((3, 13), (9.2, 6.8)))
        q.setBrush(c)
        hp = QPainterPath()
        hp.addRoundedRect(QRectF(7, 1.8, 7.5, 4), 1.2, 1.2)
        q.save()
        q.translate(10.7, 3.8)
        q.rotate(45)
        q.translate(-10.7, -3.8)
        q.drawPath(hp)
        q.restore()
    elif name == "folder":
        q.drawPath(path((2, 4), (6, 4), (7.5, 5.5), (14, 5.5), (14, 12.5), (2, 12.5), close=True))
    elif name == "doc":
        q.drawPath(path((4, 2), (9.5, 2), (12.5, 5), (12.5, 14), (4, 14), close=True))
        q.drawPath(path((9.5, 2), (9.5, 5), (12.5, 5)))
    elif name == "doc.plus":
        q.drawPath(path((3.5, 2), (9, 2), (12, 5), (12, 8.5)))
        q.drawPath(path((12, 5), (9, 5), (9, 2)))
        q.drawPath(path((3.5, 2), (3.5, 14), (8, 14)))
        q.drawPath(path((12, 10), (12, 15)))
        q.drawPath(path((9.5, 12.5), (14.5, 12.5)))
    elif name == "search":
        q.drawEllipse(QRectF(2.5, 2.5, 8, 8))
        q.drawPath(path((9.3, 9.3), (13.5, 13.5)))
    elif name == "gear":
        import math
        q.drawEllipse(QRectF(5.5, 5.5, 5, 5))
        for i in range(8):
            a = i * math.pi / 4
            q.drawLine(8 + 4.6 * math.cos(a), 8 + 4.6 * math.sin(a), 8 + 6.4 * math.cos(a), 8 + 6.4 * math.sin(a))
        q.drawEllipse(QRectF(3.4, 3.4, 9.2, 9.2))
    elif name == "box":
        q.drawPath(path((8, 1.8), (14, 4.8), (14, 11.2), (8, 14.2), (2, 11.2), (2, 4.8), close=True))
        q.drawPath(path((2, 4.8), (8, 7.8), (14, 4.8)))
        q.drawPath(path((8, 7.8), (8, 14.2)))
    elif name == "checkmark.seal":
        q.drawEllipse(QRectF(2, 2, 12, 12))
        q.drawPath(path((5, 8.2), (7.2, 10.3), (11, 5.8)))
    elif name == "appearance":
        q.drawEllipse(QRectF(2, 2, 12, 12))
        q.setBrush(c)
        half = QPainterPath()
        half.moveTo(8, 2)
        half.arcTo(QRectF(2, 2, 12, 12), 90, -180)
        half.closeSubpath()
        q.drawPath(half)
    elif name == "command":
        q.drawPath(path((5.5, 5.5), (10.5, 5.5), (10.5, 10.5), (5.5, 10.5), close=True))
        for cx, cy in ((4, 4), (12, 4), (4, 12), (12, 12)):
            q.drawEllipse(QRectF(cx - 2, cy - 2, 4, 4))
    elif name == "lightbulb":
        q.drawPath(path((6, 11), (6, 9.5)))
        q.drawPath(path((10, 11), (10, 9.5)))
        bulb = QPainterPath()
        bulb.moveTo(6, 9.5)
        bulb.cubicTo(2.5, 7.5, 3.5, 2, 8, 2)
        bulb.cubicTo(12.5, 2, 13.5, 7.5, 10, 9.5)
        q.drawPath(bulb)
        q.drawPath(path((6, 12.5), (10, 12.5)))
        q.drawPath(path((6.8, 14.3), (9.2, 14.3)))
    elif name == "terminal":
        q.drawRoundedRect(QRectF(1.8, 2.8, 12.4, 10.4), 2, 2)
        q.drawPath(path((4.5, 6), (6.5, 8), (4.5, 10)))
        q.drawPath(path((8, 10.3), (11.5, 10.3)))
    elif name == "clock":
        q.drawEllipse(QRectF(2, 2, 12, 12))
        q.drawPath(path((8, 4.8), (8, 8), (10.5, 9.5)))
    elif name == "checkmark.circle":
        q.drawEllipse(QRectF(1.5, 1.5, 13, 13))
        q.drawPath(path((5, 8.3), (7.2, 10.5), (11.2, 5.8)))
    elif name == "xmark.circle":
        q.drawEllipse(QRectF(1.5, 1.5, 13, 13))
        q.drawPath(path((5.6, 5.6), (10.4, 10.4)))
        q.drawPath(path((10.4, 5.6), (5.6, 10.4)))
    elif name == "exclamation.triangle":
        q.drawPath(path((8, 2), (14.5, 13.5), (1.5, 13.5), close=True))
        q.drawPath(path((8, 6), (8, 9.5)))
        q.setBrush(c)
        q.drawEllipse(QRectF(7.3, 11, 1.4, 1.4))
    elif name == "list.check":
        for y in (4, 8, 12):
            q.drawPath(path((2, y), (3.4, y + 1.4), (5.6, y - 1.2)))
            q.drawPath(path((8, y), (14, y)))
    elif name == "chart":
        q.drawPath(path((2, 14), (14, 14)))
        for x, h in ((3.5, 4), (7, 7.5), (10.5, 11)):
            q.drawRoundedRect(QRectF(x, 13 - h, 2.4, h), 0.8, 0.8)
    elif name == "function":                       # an italic f with brackets: ƒ( )
        q.drawPath(path((3.2, 4), (2, 8), (3.2, 12)))
        q.drawPath(path((12.8, 4), (14, 8), (12.8, 12)))
        f = QPainterPath()
        f.moveTo(10.4, 3.4)
        f.cubicTo(8.8, 2.6, 7.8, 3.6, 7.6, 5.2)
        f.lineTo(6.6, 12.4)
        f.cubicTo(6.4, 13.6, 5.6, 14, 4.8, 13.6)
        q.drawPath(f)
        q.drawPath(path((5.6, 7), (10, 7)))
    elif name == "replace":
        q.drawPath(path((3, 6), (11.5, 6)))
        q.drawPath(path((9.5, 3.8), (11.8, 6), (9.5, 8.2)))
        q.drawPath(path((13, 10.5), (4.5, 10.5)))
        q.drawPath(path((6.5, 8.3), (4.2, 10.5), (6.5, 12.7)))
    elif name == "mini":                           # a window with a small card in its corner
        q.drawRoundedRect(QRectF(1.8, 2.8, 12.4, 10.4), 2, 2)
        q.setBrush(c)
        q.drawRoundedRect(QRectF(8, 4.8, 4.4, 4), 0.8, 0.8)
    elif name == "expand":                         # two arrows pulling apart
        q.drawPath(path((9.5, 2.5), (13.5, 2.5), (13.5, 6.5)))
        q.drawPath(path((13.5, 2.5), (9, 7)))
        q.drawPath(path((6.5, 13.5), (2.5, 13.5), (2.5, 9.5)))
        q.drawPath(path((2.5, 13.5), (7, 9)))
    elif name == "pin":
        q.drawPath(path((5.5, 2.5), (10.5, 2.5), (10, 7), (12, 9.5), (4, 9.5), (6, 7), close=True))
        q.drawPath(path((8, 9.5), (8, 14)))
    elif name == "chevron.right":
        q.drawPath(path((6, 3.5), (10.5, 8), (6, 12.5)))
    elif name == "chevron.down":
        q.drawPath(path((3.5, 6), (8, 10.5), (12.5, 6)))
    q.end()
    return QIcon(pix)


def set_symbol(btn: QPushButton, name: str, on_accent: bool = False, size: int = 15) -> None:
    """Give a button an icon that is redrawn when the appearance changes."""
    from PySide6.QtCore import QSize

    def draw():
        color = ("#1d1d1f" if ACCENT_NAME == "yellow" and not DARK else "#ffffff") if on_accent else TEXT
        icon = symbol(name, color, size)
        faint = symbol(name, _mix(color, BG, 0.6) if on_accent else FAINT, size)
        for state in (QIcon.State.Off, QIcon.State.On):         # dimmed when the button is disabled
            icon.addPixmap(faint.pixmap(QSize(size, size), 3.0), QIcon.Mode.Disabled, state)
        btn.setIcon(icon)
        btn.setIconSize(QSize(size, size))
    draw()
    theme_events.changed.connect(draw)


class ComboBox(QComboBox):
    """A combo box that only reacts to the mouse wheel once it has been clicked.

    Plain Qt combo boxes change value when the wheel passes over them, so scrolling
    the options panel silently switched the C++ standard. Now the wheel scrolls the panel."""

    def __init__(self, *args):
        super().__init__(*args)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event) -> None:
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()                            # passes the wheel on to the scroll area


class SpinBox(QSpinBox):
    """Same wheel rule as ComboBox."""

    def __init__(self, *args):
        super().__init__(*args)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event) -> None:
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


def smooth_scroll(view: QAbstractItemView) -> None:
    """Scroll lists and trees by pixels rather than by whole rows."""
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    view.verticalScrollBar().setSingleStep(12)


class Segmented(QWidget):
    """A row of joined toggle buttons, one selected at a time."""

    changed = Signal(str)

    def __init__(self, values: list[str], current: str | None = None):
        super().__init__()
        self.setObjectName("segmented")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(1, 1, 1, 1)
        self._layout.setSpacing(0)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._group.buttonClicked.connect(lambda b: self.changed.emit(b.text()))
        self.set_values(values, current)

    def set_values(self, values: list[str], current: str | None = None) -> None:
        for b in self._group.buttons():
            self._group.removeButton(b)
            b.deleteLater()
        for i, value in enumerate(values):
            b = QPushButton(value)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("seg", True)
            if i == 0:
                b.setProperty("segpos", "first")
            if i == len(values) - 1:
                b.setProperty("segpos", "last")
            self._group.addButton(b)
            self._layout.addWidget(b)
        self.set_value(current if current in values else values[0])

    def value(self) -> str:
        checked = self._group.checkedButton()
        return checked.text() if checked else ""

    def set_value(self, value: str) -> None:
        for b in self._group.buttons():
            if b.text() == value:
                b.setChecked(True)


# ----------------------------------------------------------------- console
_LOCATION = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:\n]+?):(?P<line>\d+)(?::\d+)?:")


class Console(QPlainTextEdit):
    """Read-only, colour-coded output. Double-click an error line to open it (in the
    launcher's editor when it has one, else in VS Code)."""

    TAGS = ("cmd", "err", "warn", "ok", "muted", "hint")

    def __init__(self):
        super().__init__()
        self.setObjectName("console")
        self.setReadOnly(True)
        self.setFont(mono_font())
        self.setMaximumBlockCount(5000)          # old lines are dropped, memory stays flat
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self._formats = {tag: QTextCharFormat() for tag in self.TAGS}
        self._plain = QTextCharFormat()
        self._restyle()
        theme_events.changed.connect(self._restyle)

    def _restyle(self) -> None:
        """Colours of the current appearance. The same format objects are kept, so lines
        already written change colour too (Qt shares them by value: we recolour the document)."""
        before = {fmt.foreground().color().name(): tag for tag, fmt in self._formats.items()}
        before[self._plain.foreground().color().name()] = None
        colors = {"cmd": ACCENT, "err": ERR, "warn": WARN, "ok": OK, "muted": MUTED, "hint": ACCENT}
        for tag, color in colors.items():
            self._formats[tag].setForeground(QColor(color))
        self._formats["hint"].setFontItalic(False)
        self._plain.setForeground(QColor(TEXT))
        if self.document().isEmpty():
            return
        # Recolour the runs already written, without touching the text: program output
        # stays plain even if it says "error", and nothing is re-inserted (5000 lines: a few ms).
        # Neighbouring fragments of the same colour are recoloured in one call: setCharFormat
        # is the slow part, and a log is mostly long runs of one colour.
        doc = self.document()
        runs: list[tuple[int, int, str]] = []           # (start, end, old colour)
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                color = frag.charFormat().foreground().color().name()
                start, end = frag.position(), frag.position() + frag.length()
                if runs and runs[-1][2] == color and runs[-1][1] >= start - 1:
                    runs[-1] = (runs[-1][0], end, color)
                else:
                    runs.append((start, end, color))
                it += 1
            block = block.next()
        cur = QTextCursor(doc)
        cur.beginEditBlock()
        for start, end, color in runs:
            if color in before:
                tag = before[color]
                cur.setPosition(start)
                cur.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
                cur.setCharFormat(self._formats[tag] if tag else self._plain)
        cur.endEditBlock()

    @staticmethod
    def classify(line: str) -> str | None:
        low = line.lower()
        if line.startswith("$ "):
            return "cmd"
        if line.startswith("hint:") or line.startswith("💡") or line.lstrip().startswith("hint:"):
            return "hint"
        if line.startswith("✓"):
            return "ok"
        if line.startswith("✗"):
            return "err"
        if "error" in low or "fatal" in low or "undefined reference" in low:
            return "err"
        if "warning" in low:
            return "warn"
        if line.startswith("──") or "note:" in low:
            return "muted"
        return None

    def _insert(self, text: str, fmt: QTextCharFormat) -> None:
        bar = self.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 4
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text, fmt)
        if at_bottom:                             # do not jump if the user scrolled up to read
            bar.setValue(bar.maximum())

    def write(self, line: str, tag: str | None = None) -> None:
        tag = tag or self.classify(line)
        self._insert(line + "\n", self._formats.get(tag, self._plain))

    def write_raw(self, chunk: str) -> None:
        self._insert(chunk, self._plain)

    def format_for(self, line: str) -> QTextCharFormat:
        return self._formats.get(self.classify(line), self._plain)

    def append_batch(self, items: list[tuple[str, str]]) -> None:
        """Insert many ("line" | "raw", text) items in one edit, so the widget redraws once.

        Neighbours with the same colour are joined first: a program printing
        10 000 lines becomes a handful of insertions, not 10 000."""
        runs: list[tuple[str, QTextCharFormat]] = []
        for kind, text in items:
            fmt = self.format_for(text) if kind == "line" else self._plain
            text = text + "\n" if kind == "line" else text
            if runs and runs[-1][1] is fmt:
                runs[-1] = (runs[-1][0] + text, fmt)
            else:
                runs.append((text, fmt))
        if not runs:
            return
        bar = self.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 4
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.beginEditBlock()
        for text, fmt in runs:
            cursor.insertText(text, fmt)
        cursor.endEditBlock()
        if at_bottom:                             # do not jump if the user scrolled up to read
            bar.setValue(bar.maximum())

    # Set by the launcher: called with (file, line, column); returns True if it opened it.
    on_location: Callable[[str, int, int], bool] | None = None

    def mouseDoubleClickEvent(self, event) -> None:
        line = self.cursorForPosition(event.position().toPoint()).block().text().strip()
        m = _LOCATION.match(line)
        if m:
            col = re.match(r"^(?:[A-Za-z]:)?[^:\n]+?:\d+:(\d+):", line)
            column = int(col.group(1)) if col else 0
            if self.on_location and self.on_location(m.group("file"), int(m.group("line")), column):
                return
            if system.open_in_vscode(m.group("file"), int(m.group("line"))):
                return
        super().mouseDoubleClickEvent(event)


def console_panel(title: str) -> tuple[QFrame, Console]:
    frame, lay = card()
    lay.setContentsMargins(12, 8, 8, 8)
    lay.setSpacing(4)
    console = Console()
    head = row(label(title.upper(), "caps"), "stretch",
               button("Copy", lambda: QApplication.clipboard().setText(console.toPlainText()), flat=True),
               button("Clear", console.clear, flat=True), stretch_end=False)
    lay.addWidget(head)
    lay.addWidget(console, 1)
    return frame, console


# ------------------------------------------------------------- task runner
_TEXT = ("line", "raw")


class TaskRunner(QObject):
    """Runs one blocking job at a time on a worker thread.

    Workers never touch widgets and never emit Qt signals. Everything they send
    (output lines, "run this on the UI thread", "the job is done") goes into one
    queue, and a timer on the UI thread empties it every FLUSH_MS, in order:

    * a program printing in a tight loop cannot flood the event loop, so the
      window keeps scrolling and responding;
    * the done callback always comes after the job's last line;
    * no Python object crosses threads through a Qt signal. PySide6 6.12.0 has a
      bug where emitting Signal(object) corrupts memory and crashes the app.

    If output arrives faster than it can be shown, the oldest waiting part is
    dropped and a note says so. Jobs started while another runs wait their turn.
    """

    busy_changed = Signal(bool, str)

    FLUSH_MS = 40               # about 25 redraws a second
    MAX_PER_FLUSH = 60_000      # characters drawn per tick: each tick stays well under 50 ms
    MAX_BACKLOG = 300_000       # characters allowed to wait; older output is dropped

    def __init__(self, console: Console):
        super().__init__(console)                 # destroyed with its console, never after it
        self.console = console
        self.busy = False
        self._pending: list = []
        self._lock = threading.Lock()
        self._queue: deque[tuple[str, object]] = deque()
        self._size = 0                            # characters of text waiting in the queue
        self._dropped = 0
        self._timer = QTimer(self)
        self._timer.setInterval(self.FLUSH_MS)
        self._timer.timeout.connect(self.flush)
        self._awake = False                       # the timer only ticks while there is work

    # ------------------------------------------------ from any thread
    def _push(self, kind: str, payload) -> None:
        with self._lock:
            self._queue.append((kind, payload))
            wake, self._awake = not self._awake, True
            if kind in _TEXT:
                self._size += len(payload) + 1
                while self._size > self.MAX_BACKLOG:
                    # Drop the oldest text, never a call or a done marker.
                    for i, (k, old) in enumerate(self._queue):
                        if k in _TEXT and i < len(self._queue) - 1:
                            del self._queue[i]
                            self._size -= len(old) + 1
                            self._dropped += len(old) + 1
                            break
                    else:
                        break
        if wake:
            self._wake()

    def _wake(self) -> None:
        """Start the flush timer. From a worker thread the start is queued to the UI thread
        (a slot call, no Python object crosses threads)."""
        if threading.current_thread() is threading.main_thread():
            self._timer.start()
        else:
            QMetaObject.invokeMethod(self._timer, "start", Qt.ConnectionType.QueuedConnection)

    def log(self, line: str) -> None:
        self._push("line", line)

    def raw(self, chunk: str) -> None:
        self._push("raw", chunk)

    def ui(self, fn: Callable[[], None]) -> None:
        """Run fn on the UI thread, after the output sent before it."""
        self._push("call", fn)

    # ------------------------------------------------ UI thread only
    def run(self, label_text: str, job: Callable[[], object], done: Callable[[object], None] | None = None) -> None:
        if self.busy:
            self._pending.append((label_text, job, done))
            return
        self.busy = True
        with self._lock:
            self._awake = True
        self._timer.start()
        self.busy_changed.emit(True, label_text)

        def worker():
            result = None
            system.reset_cancel()
            try:
                result = job()
            except Exception:  # noqa: BLE001  (show any failure in the console)
                for line in traceback.format_exc().rstrip().splitlines():
                    self.log("error: " + line if line.startswith("Traceback") else line)
            finally:
                self._push("done", (done, result))

        threading.Thread(target=worker, daemon=True).start()

    def flush(self, everything: bool = False) -> None:
        """Handle what the workers queued: draw a slice of output, run calls in order."""
        while True:
            batch: list[tuple[str, str]] = []
            event = None
            with self._lock:
                size = 0
                while self._queue and (everything or size < self.MAX_PER_FLUSH):
                    kind, payload = self._queue[0]
                    if kind not in _TEXT:
                        event = self._queue.popleft()
                        break
                    self._queue.popleft()
                    batch.append((kind, payload))
                    size += len(payload) + 1
                self._size -= size
                dropped, self._dropped = self._dropped, 0
            if dropped:
                batch.insert(0, ("line", f"[... {dropped:,} characters of output skipped: it came faster "
                                         "than the window can show it ...]"))
            if batch:
                self.console.append_batch(batch)
            if event is None:
                with self._lock:                  # nothing left and nothing running: sleep
                    if not self._queue and not self.busy:
                        self._awake = False
                        self._timer.stop()
                return
            kind, payload = event
            if kind == "call":
                try:
                    payload()
                except Exception:  # noqa: BLE001
                    self.console.write("error: " + traceback.format_exc().rstrip().splitlines()[-1])
            else:
                self._complete(*payload)
            if not everything and size >= self.MAX_PER_FLUSH:
                return                            # the rest waits for the next tick

    def _complete(self, done, result) -> None:
        self.busy = False
        self.busy_changed.emit(False, "")
        if done:
            done(result)
        if self._pending and not self.busy:
            self.run(*self._pending.pop(0))

    def cancel(self) -> None:
        """Stop the running job's commands and forget queued jobs."""
        self._pending.clear()
        if self.busy:
            self.log("Cancelling...")
            system.cancel_running()


# ----------------------------------------------------------- command palette
from .fuzzy import fuzzy_score  # noqa: E402  (kept here: ui.fuzzy_score is used by the palette and tests)


class CommandPalette:
    """Spotlight-like search over actions and files (Ctrl+K). items: dicts with
    title, detail, icon (symbol name or QIcon), run (callable)."""

    def __init__(self, parent: QWidget, items: list[dict], placeholder: str = "Search files and actions"):
        from PySide6.QtWidgets import QDialog, QGraphicsDropShadowEffect, QLineEdit, QListWidget, QListWidgetItem
        self._QListWidgetItem = QListWidgetItem
        self.items = items
        self.dialog = d = QDialog(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        d.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        d.setModal(True)
        outer = QVBoxLayout(d)
        outer.setContentsMargins(24, 24, 24, 24)
        box = QFrame()
        box.setObjectName("palettebox")
        shadow = QGraphicsDropShadowEffect(box)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 120 if DARK else 60))
        box.setGraphicsEffect(shadow)
        outer.addWidget(box)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(6)
        self.field = QLineEdit()
        self.field.setObjectName("palettefield")
        self.field.setPlaceholderText(placeholder)
        self.field.addAction(symbol("search", MUTED, 18), QLineEdit.ActionPosition.LeadingPosition)
        lay.addWidget(self.field)
        lay.addWidget(divider())
        self.list = QListWidget()
        self.list.setObjectName("palette")
        self.list.setIconSize(QSize_(18))
        self.list.setUniformItemSizes(True)
        lay.addWidget(self.list, 1)
        self.hint = label("↑ ↓ to move · Enter to open · Esc to close", "faint")
        lay.addWidget(self.hint)
        self.field.textChanged.connect(self._filter)
        self.field.installEventFilter(_PaletteKeys(self))
        self.list.itemActivated.connect(lambda _it: self._run())
        self.list.itemClicked.connect(lambda _it: self._run())
        w = min(680, max(520, parent.width() // 2)) if parent else 600
        d.resize(w + 48, 460)
        if parent:
            g = parent.geometry()
            d.move(g.x() + (g.width() - d.width()) // 2, g.y() + 70)
        self._filter("")

    def _filter(self, text: str) -> None:
        self.list.clear()
        scored = []
        for n, it in enumerate(self.items):
            sc = fuzzy_score(text, it["title"])
            sd = fuzzy_score(text, it.get("detail", "")) if text else None
            best = max([s for s in (sc, (sd - 200) if sd is not None else None) if s is not None], default=None)
            if best is not None:
                scored.append((-best if text else n, n, it))
        scored.sort(key=lambda x: (x[0], x[1]))
        for _, _, it in scored[:80]:
            row = self._QListWidgetItem(it["title"] + (f"     {it['detail']}" if it.get("detail") else ""))
            icon = it.get("icon")
            if isinstance(icon, str):
                icon = symbol(icon, MUTED, 16)
            if icon is not None:
                row.setIcon(icon)
            row.setData(Qt.ItemDataRole.UserRole, it)
            self.list.addItem(row)
        if self.list.count():
            self.list.setCurrentRow(0)

    def move(self, step: int) -> None:
        n = self.list.count()
        if n:
            self.list.setCurrentRow((self.list.currentRow() + step) % n)

    def _run(self) -> None:
        cur = self.list.currentItem()
        if not cur:
            return
        it = cur.data(Qt.ItemDataRole.UserRole)
        self.dialog.accept()
        QTimer.singleShot(0, it["run"])

    def exec(self) -> None:
        self.field.setFocus()
        self.dialog.exec()


def QSize_(n: int):
    from PySide6.QtCore import QSize
    return QSize(n, n)


class _PaletteKeys(QObject):
    def __init__(self, palette: CommandPalette):
        super().__init__(palette.dialog)
        self.p = palette

    def eventFilter(self, obj, event) -> bool:
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.KeyPress:
            k = event.key()
            if k == Qt.Key.Key_Down:
                self.p.move(1)
                return True
            if k == Qt.Key.Key_Up:
                self.p.move(-1)
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.p._run()
                return True
            if k == Qt.Key.Key_Escape:
                self.p.dialog.reject()
                return True
        return False


# ----------------------------------------------------------- new file dialog
def new_file_dialog(parent: QWidget, folder: Path, templates: list, default_lang: str = "cpp"):
    """Ask for a name and a template. Returns (name, template key) or None."""
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import QDialog, QLineEdit, QListWidget, QListWidgetItem
    d = QDialog(parent)
    d.setWindowTitle("New file")
    d.resize(640, 560)
    lay = QVBoxLayout(d)
    lay.setContentsMargins(22, 18, 22, 18)
    lay.setSpacing(8)
    lay.addWidget(label("New file", "title"))
    lay.addWidget(label(f"In {folder}", "muted", wrap=True))
    lay.addSpacing(6)
    lay.addWidget(label("NAME", "caps"))
    name = QLineEdit()
    name.setPlaceholderText("main")
    lay.addWidget(name)
    lay.addSpacing(4)
    lay.addWidget(label("START FROM", "caps"))
    lst = QListWidget()
    lst.setObjectName("palette")
    lst.setIconSize(QSize_(18))
    lst.setSpacing(2)
    lst.setWordWrap(True)
    for t in templates:
        item = QListWidgetItem(f"{t.title}\n{t.description}")
        item.setIcon(file_icon(t.lang))
        item.setSizeHint(QSize(0, 50))
        item.setData(Qt.ItemDataRole.UserRole, t.key)
        lst.addItem(item)
    start = next((i for i, t in enumerate(templates) if t.lang == default_lang), 0)
    lst.setCurrentRow(start)
    lay.addWidget(lst, 1)
    ok = button("Create", d.accept, primary=True)
    ok.setDefault(True)
    lay.addWidget(row("stretch", button("Cancel", d.reject), ok, stretch_end=False))
    lst.itemDoubleClicked.connect(lambda _i: d.accept())
    style_window(d)
    name.setFocus()
    if d.exec() != QDialog.DialogCode.Accepted or not lst.currentItem():
        return None
    return name.text().strip() or "main", lst.currentItem().data(Qt.ItemDataRole.UserRole)


# ------------------------------------------------------ grouped settings lists
class Group(QFrame):
    """An inset grouped list, as in System Settings: rows on one rounded surface, a hairline
    between neighbours. The hairlines are painted, not widgets: every widget makes a theme
    switch slower (Qt re-applies the style sheet to each one). Call refresh() after hiding
    or showing rows."""

    INSET = 14

    def __init__(self):
        super().__init__()
        self.setObjectName("group")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 2, 0, 2)
        self._lay.setSpacing(0)
        self._rows: list[QWidget] = []

    def add(self, widget: QWidget) -> QWidget:
        self._lay.addWidget(widget)
        self._rows.append(widget)
        return widget

    def refresh(self) -> None:
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        shown = [w for w in self._rows if not w.isHidden()]
        if len(shown) < 2:
            return
        q = QPainter(self)
        q.setPen(QPen(QColor(SEPARATOR), 1))
        for w in shown[1:]:
            y = w.geometry().top()
            q.drawLine(self.INSET, y, self.width() - 1, y)
        q.end()


class SwitchRow(QWidget):
    """Title (and a faint detail line) on the left, a switch on the right. Clicking anywhere
    on the row flips the switch. `box` is the QCheckBox, `title` its text."""

    def __init__(self, title: str, detail: str = "", checked: bool = False, tip: str = ""):
        super().__init__()
        self.setObjectName("grouprow")
        self.title = title
        self.box = QCheckBox()
        self.box.setChecked(checked)
        self.box.setAccessibleName(title)
        self.box.setProperty("title", title)
        self.box.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 7, 12, 7)
        lay.setSpacing(10)
        text = QVBoxLayout()
        text.setSpacing(1)
        self.label = label(title, "rowtitle")
        text.addWidget(self.label)
        self._text = text
        self.detail = label(detail, "rowdetail", wrap=True) if detail else None
        if self.detail:
            text.addWidget(self.detail)
        lay.addLayout(text, 1)
        lay.addWidget(self.box, 0, Qt.AlignmentFlag.AlignVCenter)
        self._tip = tip
        if tip:
            self.setToolTip(tip)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self.box.isEnabled() and event.button() == Qt.MouseButton.LeftButton:
            self.box.toggle()
        super().mouseReleaseEvent(event)

    def set_available(self, why_not: str = "") -> None:
        """Grey the switch out, with the reason as its tooltip, or ("") make it work again.
        Its on/off state is kept: it only waits for a language that has this option."""
        self.box.setEnabled(not why_not)
        self.label.setEnabled(not why_not)
        self.setToolTip(why_not or self._tip)


class FieldRow(QWidget):
    """A title and a control: side by side, or the control under the title (stacked=True)
    for wide fields such as Arguments or the Input box."""

    def __init__(self, title: str, control: QWidget, detail: str = "", stacked: bool = False):
        super().__init__()
        self.setObjectName("grouprow")
        self.control = control
        outer = QVBoxLayout(self) if stacked else QHBoxLayout(self)
        outer.setContentsMargins(14, 7, 12, 8)
        outer.setSpacing(6 if stacked else 10)
        head = QVBoxLayout()
        head.setSpacing(1)
        self.label = label(title, "rowtitle")
        head.addWidget(self.label)
        self.detail = label(detail, "rowdetail", wrap=True) if detail else None
        if self.detail:
            head.addWidget(self.detail)
        outer.addLayout(head, 0 if stacked else 1)
        outer.addWidget(control, 1 if stacked else 0)

    def set_title(self, text: str) -> None:
        self.label.setText(text)


def section(text: str) -> QLabel:
    """Caption above a Group, small capitals like Apple's grouped lists."""
    return label(text.upper(), "section")


class Disclosure(QWidget):
    """A section caption with an arrow that shows or hides what is under it (`body`), like
    Finder's "Show more". Settings people rarely change live here, folded away."""

    toggled = Signal(bool)

    def __init__(self, text: str, expanded: bool = False):
        super().__init__()
        self._text = text.upper()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.header = QWidget()
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header.setToolTip("Show or hide")
        self.header.mouseReleaseEvent = self._clicked
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        self.arrow = QLabel()
        self.caption = label(self._text, "section")
        hl.addWidget(self.caption)
        hl.addWidget(self.arrow)
        hl.addStretch(1)
        lay.addWidget(self.header)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(6)
        lay.addWidget(self.body)
        self.set_expanded(expanded)
        theme_events.changed.connect(lambda: self.set_expanded(self.expanded))   # arrow in the new colours

    def _clicked(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.set_expanded(not self.expanded)
            self.toggled.emit(self.expanded)

    def set_expanded(self, on: bool) -> None:
        self.expanded = on
        self.arrow.setPixmap(symbol("chevron.down" if on else "chevron.right", MUTED, 12).pixmap(12, 12))
        self.body.setVisible(on)


# ------------------------------------------------------------ activity view
class ActivityView(QFrame):
    """Xcode's activity view: the current file and what is happening, in the middle of
    the toolbar. Holds the status dot, the status text and a thin progress bar."""

    def __init__(self):
        super().__init__()
        self.setObjectName("activity")
        self.setMinimumWidth(340)
        self.setMaximumWidth(560)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 5, 12, 4)
        outer.setSpacing(3)
        line = QHBoxLayout()
        line.setSpacing(7)
        self.dot = Dot("missing")
        self.file = label("No file", "activityfile")
        self.sep = label("·", "faint")
        self.status = label("Ready", "muted")
        self.status.setMinimumWidth(60)
        line.addWidget(self.dot)
        line.addWidget(self.file)
        line.addWidget(self.sep)
        line.addWidget(self.status, 1)
        self.extra = QHBoxLayout()
        self.extra.setSpacing(4)
        line.addLayout(self.extra)
        outer.addLayout(line)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(3)
        self.progress.setVisible(False)
        outer.addWidget(self.progress)

    def set_file(self, name: str) -> None:
        self.file.setText(name or "No file")

    def set_status(self, state: str, text: str) -> None:
        self.dot.set(state)
        self.status.setText(text)
        self.status.setToolTip(text)


# ------------------------------------------------------------------- HUD
class Hud(QFrame):
    """A short Apple-style notice that fades in over the window and away again
    ("Build Succeeded", "3 of 4 tests passed"). A child widget, not a window: it never
    takes the focus and needs no window manager support."""

    SHOW_MS = 1600

    def __init__(self, parent: QWidget):
        from PySide6.QtWidgets import QGraphicsDropShadowEffect
        super().__init__(parent)
        self.setObjectName("hudhost")
        self.setStyleSheet("QFrame#hudhost { background: transparent; }")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        host = QHBoxLayout(self)
        host.setContentsMargins(24, 16, 24, 28)          # room for the shadow
        self.card = QFrame()
        self.card.setObjectName("hud")
        host.addWidget(self.card)
        lay = QHBoxLayout(self.card)
        lay.setContentsMargins(18, 12, 22, 12)
        lay.setSpacing(10)
        self.icon = QLabel()
        self.text = QLabel()
        lay.addWidget(self.icon)
        lay.addWidget(self.text)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 110))
        self.card.setGraphicsEffect(shadow)
        self._shadow = shadow
        self._fx = QGraphicsOpacityEffect(self)
        self._fx.setOpacity(0.0)
        self.setGraphicsEffect(self._fx)
        self._anim = QPropertyAnimation(self._fx, b"opacity", self)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._faded)
        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.timeout.connect(lambda: self._fade(0.0, 380))
        self.hide()

    def show_message(self, text: str, state: str = "ok") -> None:
        name, color = {"ok": ("checkmark.circle", OK), "error": ("xmark.circle", ERR),
                       "warn": ("exclamation.triangle", WARN)}.get(state, ("checkmark.circle", ACCENT))
        self.icon.setPixmap(symbol(name, color, 22).pixmap(22, 22))
        self.text.setText(text)
        self._shadow.setColor(QColor(0, 0, 0, 150 if DARK else 55))
        self.adjustSize()
        par = self.parentWidget()
        self.move((par.width() - self.width()) // 2, par.height() - self.height() - 24)
        self.raise_()
        self.show()
        self._hold.stop()
        self._fade(1.0, 160)
        self._hold.start(self.SHOW_MS)

    def _fade(self, target: float, ms: int) -> None:
        self._anim.stop()
        self._anim.setDuration(ms)
        self._anim.setStartValue(self._fx.opacity())
        self._anim.setEndValue(target)
        self._anim.start()

    def _faded(self) -> None:
        if self._fx.opacity() < 0.01:
            self.hide()
