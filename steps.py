"""Editable mouse paths and typing sequences."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHeaderView, QLineEdit, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from engine import validate_gap
from widgets import Number, button, field, label, row


def coordinate(value):
    if not value.removeprefix("-").isascii() or not value.removeprefix("-").isdigit():
        raise ValueError("Enter whole numbers for X and Y, or pick a point with F8.")
    return int(value)


class StepEditor(QWidget):
    pick = Signal()
    warning = Signal(str)

    def __init__(self, mouse):
        super().__init__()
        self.mouse = mouse
        self.steps = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        if mouse:
            add = button("Pick point   F8", "target", self.pick.emit, name="key")
            layout.addWidget(row(label("Click order", "field"), None, add))
        else:
            self.entry = QLineEdit(placeholderText="Text to type")
            self.entry.setAccessibleName("New text step")
            self.entry.returnPressed.connect(self.add_text)
            layout.addWidget(row((self.entry, 1), button("Add", "add", self.add_text),
                                 button("Enter", "return", lambda: self.append((None, 100)))))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["#", "Position" if mouse else "Text or key", "Gap after"])
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 42)
        self.table.setColumnWidth(2, 116)
        self.table.verticalHeader().hide()
        self.table.setMinimumHeight(106)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.cellDoubleClicked.connect(lambda *_: self.edit())
        self.table.itemSelectionChanged.connect(self._actions)
        layout.addWidget(self.table, 1)
        self.edit_btn = button("Edit step", "edit", self.edit)
        self.tools = [button("", glyph, fn, name="tool", tip=tip) for glyph, fn, tip in (
            ("up", lambda: self.move(-1), "Move up"),
            ("down", lambda: self.move(1), "Move down"),
            ("copy", self.duplicate, "Duplicate step"),
            ("trash", self.remove, "Delete step"),
        )]
        layout.addWidget(row(self.edit_btn, None, *self.tools, gap=6))
        self._actions()

    def _actions(self):
        index = self.table.currentRow()
        selected = bool(self.table.selectedItems())
        self.edit_btn.setEnabled(selected)
        for btn in self.tools:
            btn.setEnabled(selected)
        self.tools[0].setEnabled(selected and index > 0)
        self.tools[1].setEnabled(selected and index < len(self.steps) - 1)

    def add_text(self):
        if not self.entry.text():
            self.warning.emit("Type some text before adding a step.")
            return
        self.append((self.entry.text(), 100))
        self.entry.clear()
        self.entry.setFocus()

    def append(self, step):
        self.steps.append(step)
        self.refresh(len(self.steps) - 1)
        self.warning.emit("")

    def refresh(self, index=0):
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.steps))
        for i, step in enumerate(self.steps):
            desc = f"X  {step[0]}     Y  {step[1]}" if self.mouse else (
                "↵  Enter" if step[0] is None else f"“{step[0]}”"
            )
            for col, value in enumerate((str(i + 1), desc, f"{step[-1]} ms")):
                self.table.setItem(i, col, QTableWidgetItem(value))
        if self.steps:
            self.table.selectRow(min(index, len(self.steps) - 1))
        self._actions()

    def move(self, offset):
        i = self.table.currentRow()
        j = i + offset
        if 0 <= i < len(self.steps) and 0 <= j < len(self.steps):
            self.steps[i], self.steps[j] = self.steps[j], self.steps[i]
            self.refresh(j)

    def duplicate(self):
        i = self.table.currentRow()
        self.steps.insert(i + 1, self.steps[i])
        self.refresh(i + 1)

    def remove(self):
        i = self.table.currentRow()
        self.steps.pop(i)
        self.refresh(i)

    def edit(self):
        i = self.table.currentRow()
        step = self.steps[i]
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Edit step {i + 1}")
        dialog.setMinimumWidth(325)
        layout = QVBoxLayout(dialog)
        layout.setSpacing(14)
        if self.mouse:
            x, y = Number(step[0]), Number(step[1])
            layout.addWidget(row((field("X", x), 1), (field("Y", y), 1)))
        elif step[0] is not None:
            value = QLineEdit(step[0])
            layout.addWidget(field("Text to type", value))
        else:
            layout.addWidget(label("↵  Enter"))
        gap = Number(step[-1], "ms")
        layout.addWidget(field("Wait after this step", gap))
        error = label("", "notice")
        error.setWordWrap(True)
        error.hide()
        layout.addWidget(error)

        def save():
            try:
                ms = validate_gap(gap.text())
                if self.mouse:
                    updated = (coordinate(x.text()), coordinate(y.text()), ms)
                elif step[0] is not None:
                    if not value.text():
                        raise ValueError("Enter text for this step.")
                    updated = (value.text(), ms)
                else:
                    updated = (None, ms)
            except ValueError as exc:
                error.setText(str(exc))
                error.show()
                return
            self.steps[i] = updated
            self.refresh(i)
            dialog.accept()

        layout.addWidget(row(None, button("Cancel", handler=dialog.reject),
                             button("Save step", handler=save, name="key")))
        dialog.exec()
