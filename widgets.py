"""Reusable Qt controls and the app's small, scalable icon set."""
from pathlib import Path
from functools import lru_cache

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor, QPalette
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSizePolicy, QVBoxLayout,
)

ASSETS = Path(__file__).resolve().parent / "assets"
INK = "#D3D4E2"
LILAC = "#BCA9FF"
ICONS = {
    "mouse": "M5 10a7 7 0 0 1 14 0v5a7 7 0 0 1-14 0Z M12 3v6",
    "left": "M5 10a7 7 0 0 1 14 0v5a7 7 0 0 1-14 0Z M12 3v7H5 M9 6v2",
    "right": "M5 10a7 7 0 0 1 14 0v5a7 7 0 0 1-14 0Z M12 3v7h7 M15 6v2",
    "path": "M8 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0h10a3 3 0 1 1 0 6H6a3 3 0 1 0 0 6h10a3 3 0 1 1 6 0 3 3 0 1 1-6 0",
    "keyboard": "M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2Z M6 9h.2M10 9h.2M14 9h.2M18 9h.2 M6 12h.2M10 12h.2M14 12h.2M18 12h.2 M8 15.5h8",
    "text": "M4 7V4h16v3M12 4v16M8 20h8",
    "cursor": "M4 3 20 10 13 13 10 20Z M13 13l7 7",
    "target": "M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0ZM12 1v6m0 10v6M1 12h6m10 0h6M12 12h.01",
    "click": "M9 9l4 12 2-6 6-2Z M15 15l6 6 M8 2v2M3 3l2 2M2 8h2M3 13l2-2M13 3l-2 2",
    "double": "M9 9l4 12 2-6 6-2Z M15 15l6 6 M5 11a5 5 0 0 1 6-6 M2 13A9 9 0 0 1 13 2",
    "folder": "M2 7V5q0-1 1-1h6l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2Z M2 10h20",
    "pin": "M15 3l6 6-3 1-4 5-1 4-8-8 4-1 5-4Z M9 15l-6 6",
    "help": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 4.5 2.6Q12 12.5 12 14 M12 17h.01",
    "speed": "M3.6 18a10 10 0 1 1 16.8 0Z M16 9l-4 5 M12 14h.01",
    "clock": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2",
    "loop": "M19 8H7a5 5 0 0 0-5 5 M16 4l4 4-4 4 M5 16h12a5 5 0 0 0 5-5 M8 12l-4 4 4 4",
    "play": "M6 4q0-1.5 1.4-.7l13 8q1 .7 0 1.4l-13 8q-1.4.8-1.4-.7Z",
    "stop": "M6 5h12q1 0 1 1v12q0 1-1 1H6q-1 0-1-1V6q0-1 1-1Z",
    "add": "M12 5v14M5 12h14",
    "minus": "M5 12h14",
    "edit": "M4 16 17 3l4 4L8 20l-5 1Z M14 6l4 4",
    "up": "M12 20V4 M5 11l7-7 7 7",
    "down": "M12 4v16 M5 13l7 7 7-7",
    "copy": "M10 9h9q2 0 2 2v8q0 2-2 2h-9q-2 0-2-2v-8q0-2 2-2ZM4 15H3V3h12v2",
    "trash": "M3 6h18M9 6V3h6v3 M5 6l1 15h12l1-15M10 10v7M14 10v7",
    "return": "M20 5v9H4m5-5-5 5 5 5",
    "save": "M4 3h12l5 5v13H3V3ZM8 3v6h8V3M8 21v-7h8v7",
    "reset": "M3 11a9 9 0 1 1 2 7M3 5v6h6",
    "infinite": "M12 12C9 7 8 7 6 7a5 5 0 0 0 0 10c2 0 3 0 6-5s4-5 6-5a5 5 0 0 1 0 10c-2 0-3 0-6-5",
}


@lru_cache(maxsize=128)
def icon(name, color=INK):
    fill = color if name in {"play", "stop"} else "none"
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path d="{ICONS[name]}" stroke="{color}" stroke-width="1.8" '
           f'stroke-linejoin="round" stroke-linecap="round" fill="{fill}"/></svg>')
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pixmap)


def theme(app):
    app.setStyle("Fusion")
    palette = QPalette()
    for role, color in {
        QPalette.Window: "#13141C", QPalette.WindowText: "#F3F3FA", QPalette.Base: "#15161F",
        QPalette.Text: "#F3F3FA", QPalette.ButtonText: INK, QPalette.Button: "#262834",
        QPalette.Highlight: "#6246BD", QPalette.HighlightedText: "white",
        QPalette.PlaceholderText: "#9091A5", QPalette.ToolTipBase: "#292A37",
        QPalette.ToolTipText: "#F3F3FA",
    }.items():
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setWindowIcon(QIcon(str(ASSETS / "icon.png")))
    style = (ASSETS / "theme.qss").read_text(encoding="utf-8")
    app.setStyleSheet(style.replace("@ASSETS", ASSETS.as_posix()))


def panel(name="", padding=0, spacing=10, *, horizontal=False):
    box = QFrame()
    box.setObjectName(name)
    layout = (QHBoxLayout if horizontal else QVBoxLayout)(box)
    layout.setContentsMargins(*((padding,) * 4 if isinstance(padding, int) else padding))
    layout.setSpacing(spacing)
    return box, layout


def row(*items, gap=10):
    widget, layout = panel(spacing=gap, horizontal=True)
    for item in items:
        if item is None:
            layout.addStretch()
        elif isinstance(item, tuple):
            layout.addWidget(*item)
        else:
            layout.addWidget(item)
    return widget


def label(text, name=""):
    result = QLabel(text, objectName=name)
    result.setTextFormat(Qt.PlainText)
    return result


def field(text, widget):
    container, layout = panel(spacing=8)
    title = label(text, "field")
    title.setBuddy(widget)
    layout.addWidget(title)
    layout.addWidget(widget)
    widget.setAccessibleName(text)
    return container


def separator(vertical=False):
    line = QFrame(objectName="line")
    if vertical:
        line.setFixedSize(1, 32)
    else:
        line.setFixedHeight(1)
    return line


def button(text="", glyph="", handler=None, *, name="", tip="", size=17):
    btn = QPushButton(" " + text if glyph and text else text, objectName=name)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setAutoDefault(False)
    if glyph:
        btn.setIcon(icon(glyph))
        btn.setIconSize(QSize(size, size))
    if handler:
        btn.clicked.connect(handler)
    if tip:
        btn.setToolTip(tip)
        btn.setAccessibleName(tip)
    return btn


class Segments(QFrame):
    changed = Signal(int)

    def __init__(self, choices, name="segments"):
        super().__init__(objectName=name)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(3)
        self.group = QButtonGroup(self)
        for i, (title, glyph) in enumerate(choices):
            btn = button(title, glyph, name="segment", size=19 if name == "modes" else 16)
            btn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            btn.setCheckable(True)
            if glyph:
                btn.toggled.connect(lambda checked, b=btn, g=glyph: b.setIcon(icon(g, LILAC if checked else INK)))
            self.group.addButton(btn, i)
            layout.addWidget(btn, 1)
        self.select(0)
        self.group.idToggled.connect(self._toggled)

    def _toggled(self, index, checked):
        if checked:
            self.changed.emit(index)

    def select(self, index):
        self.group.button(index).setChecked(True)

    def index(self):
        return self.group.checkedId()


class Choice(QComboBox):
    def __init__(self, items):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        for title, glyph in items:
            self.addItem(icon(glyph), " " + title)

    def wheelEvent(self, event):
        event.ignore()


class Number(QFrame):
    def __init__(self, value, unit="", step=None, limits=(0, 60)):
        super().__init__(objectName="number")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 2, 6 if step else 12, 2)
        layout.setSpacing(4)
        self.edit = QLineEdit(str(value), objectName="inner")
        self.edit.setMaxLength(16)
        self.edit.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        layout.addWidget(self.edit, 1)
        self.setFocusProxy(self.edit)
        if unit:
            layout.addWidget(label(unit, "muted"))
        if step:
            layout.addSpacing(4)
            for glyph, delta in (("minus", -step), ("add", step)):
                btn = button("", glyph, name="adjust", tip="Decrease" if delta < 0 else "Increase")
                btn.setAutoRepeat(True)
                btn.clicked.connect(lambda _, d=delta: self._step(d, limits))
                layout.addWidget(btn)

    def setAccessibleName(self, text):
        self.edit.setAccessibleName(text)
        super().setAccessibleName(text)

    def _step(self, delta, limits):
        try:
            value = int(self.text())
        except ValueError:
            value = limits[0]
        self.set(max(limits[0], min(limits[1], value + delta)))

    def set(self, value):
        self.edit.setText(str(value))

    def text(self):
        return self.edit.text().strip()
