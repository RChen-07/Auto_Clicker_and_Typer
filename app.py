"""Auto Clicker desktop application for Windows and macOS."""
import math
from pathlib import Path
import sys

from PySide6.QtCore import QEvent, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QInputDialog, QLineEdit, QMainWindow, QMenu, QMessageBox,
    QScrollArea, QWidget,
)

# Keep the publicly used helper functions available to existing scripts.
from engine import (
    Plan, Runner, Snapshot, action_interval_seconds, has_reached_repeat_limit,
    is_interval_input, is_rate_input, is_repeat_input, key_from_name, normalize_key,
    random_rate_interval_seconds, run_keyboard_sequence_cycle, run_sequence_cycle,
    send_keyboard_input, validate_gap, validate_hotkey, validate_interval, validate_rate,
    validate_rate_range, validate_repeat_times,
)
from profiles import Profiles
from shortcuts import Shortcuts
from steps import StepEditor, coordinate
from widgets import (
    ASSETS, Choice, LILAC, Number, Segments, button, field, icon, label, panel,
    row, separator, theme,
)

MODES = ("click", "sequence", "key", "text")
BUTTONS = ("left", "right", "middle")
ACTIVE = {"running", "countdown", "stopping"}
STATES = {
    "idle": "Ready", "running": "Running", "stopping": "Stopping",
    "stopped": "Stopped", "complete": "Complete", "error": "Failed",
}


def key_label(name):
    return "Space" if name == " " else name.upper().replace("_", " ")


def badge(glyph, color=LILAC, size=19):
    item = label("")
    item.setPixmap(icon(glyph, color).pixmap(size, size))
    item.setFixedSize(size, size)
    return item


class ScreenClicker(QMainWindow):
    def __init__(self, *, shortcuts=None, runner=None, profiles=None, smoke=False):
        super().__init__()
        self.setWindowTitle("Auto Clicker")
        self.runner = runner or Runner()
        self.shortcuts = shortcuts or Shortcuts()
        path = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        self.profiles = profiles or Profiles(Path(path) / "profiles.json")
        self.profile_name = ""
        self.hotkey, self.key = "f6", "a"
        self.capture = ""
        self.running = False
        self.issue = ""
        self.last_state = ""
        self.auto_minimized = False
        self._last_render = None
        self._build()
        self.click_type.currentIndexChanged.connect(self._rate)
        self._sync()
        self._render(Snapshot())
        self.setMinimumSize(745, 425)
        self.resize(840, min(650, max(425, self.screen().availableGeometry().height() - 65)))
        self.setFocus()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        if not smoke:
            self._connect()
            self.timer.start(25)
        QApplication.instance().installEventFilter(self)

    @property
    def mode(self):
        return MODES[self.modes.index()]

    def _build(self):
        page, layout = panel("page", spacing=0)
        self.setCentralWidget(page)
        bar, header = panel(padding=(24, 18, 24, 17), horizontal=True)
        logo = label("")
        logo.setPixmap(QPixmap(str(ASSETS / "icon.png")).scaled(35, 35, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        header.addWidget(logo)
        header.addWidget(label("Auto Clicker", "title"))
        header.addStretch()
        self.profile_btn = button("Profiles", "folder", name="profiles")
        self.profile_menu = QMenu(self)
        self.profile_menu.aboutToShow.connect(self._profiles_menu)
        self.profile_btn.setMenu(self.profile_menu)
        header.addWidget(self.profile_btn)
        self.pin = button("", "pin", self._pin, name="tool", tip="Always on top")
        self.pin.setCheckable(True)
        header.addWidget(self.pin)
        self.help = button("", "help", self._help, name="tool", tip="Shortcuts and help")
        header.addWidget(self.help)
        layout.addWidget(bar)

        self.notice = label("", "notice")
        self.notice.setWordWrap(True)
        self.notice.hide()
        self.notice_bar, notice_layout = panel(padding=(24, 0, 24, 10), horizontal=True)
        self.retry = button("Retry", "reset", self._connect)
        notice_layout.addWidget(self.notice, 1)
        notice_layout.addWidget(self.retry)
        self.notice_bar.hide()
        layout.addWidget(self.notice_bar)

        self.modes = Segments([("Mouse click", "mouse"), ("Mouse path", "path"),
                               ("Repeat key", "keyboard"), ("Type text", "text")], "modes")
        self.modes.changed.connect(self._sync)
        nav, nav_layout = panel(padding=(24, 0, 24, 15))
        nav_layout.addWidget(self.modes)
        layout.addWidget(nav)
        self.content, columns = panel(padding=(24, 0, 24, 19), spacing=15, horizontal=True)
        columns.addWidget(self._main_card(), 5)
        columns.addWidget(self._session_card(), 3)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.content)
        layout.addWidget(scroll, 1)
        self.scroll = scroll
        layout.addWidget(self._footer())

    def _main_card(self):
        card, controls = panel("card", 20, 13)
        self.mouse_button = Choice([("Left", "left"), ("Right", "right"), ("Middle", "mouse")])
        self.click_type = Choice([("Single click", "click"), ("Double click", "double")])
        self.mouse_options = row((field("Mouse button", self.mouse_button), 1),
                                 (field("Click type", self.click_type), 1), gap=16)
        controls.addWidget(self.mouse_options)
        self.where = Segments([("Follow cursor", "cursor"), ("Fixed point", "target")])
        self.where.changed.connect(self._sync)
        self.where_field = field("Click position", self.where)
        controls.addWidget(self.where_field)
        self.x, self.y = Number(""), Number("")
        for axis, number in (("X", self.x), ("Y", self.y)):
            number.setAccessibleName(axis)
            number.edit.setPlaceholderText(axis)
        self.coords = row(label("X", "muted"), (self.x, 1), label("Y", "muted"), (self.y, 1),
                          button("Pick point   F8", "target", lambda: self._begin("point")))
        controls.addWidget(self.coords)
        self.key_btn = button("A", "keyboard", lambda: self._begin("key"), name="key")
        self.key_panel, key_layout = panel()
        key_layout.addWidget(field("Key to repeat", self.key_btn))
        key_layout.addWidget(label("Click the key above, then press a new key to assign it.", "muted"))
        controls.addWidget(self.key_panel)
        self.path, self.text = StepEditor(True), StepEditor(False)
        self.path.pick.connect(lambda: self._begin("step"))
        for editor in (self.path, self.text):
            editor.warning.connect(self._message)
            controls.addWidget(editor, 1)
        controls.addStretch()
        controls.addWidget(separator())
        self.timing = Segments([("Fixed", ""), ("Random", "")], "smallSegments")
        self.timing.setFixedWidth(167)
        self.timing.changed.connect(self._sync)
        self.timing_label = label("Interval", "field")
        controls.addWidget(row(badge("clock"), self.timing_label, None, self.timing, gap=7))
        self.interval = Number(100, "ms")
        self.interval.setAccessibleName("Interval in milliseconds")
        self.interval.edit.textChanged.connect(self._rate)
        self.speed_label = label("", "rate")
        self.speed_label.setMinimumWidth(130)
        self.interval_row = row((self.interval, 1), badge("speed"), self.speed_label)
        controls.addWidget(self.interval_row)
        self.quick = []
        for ms in (50, 100, 250, 500, 1000):
            preset = button("1 s" if ms == 1000 else f"{ms} ms", name="preset")
            preset.setCheckable(True)
            preset.clicked.connect(lambda _, value=ms: self._preset(value))
            self.quick.append((preset, ms))
        self.presets = row(*[(btn, 1) for btn, _ in self.quick], gap=8)
        controls.addWidget(self.presets)
        self.minimum, self.maximum = Number(5, "min"), Number(10, "max")
        self.minimum.setAccessibleName("Minimum actions per second")
        self.maximum.setAccessibleName("Maximum actions per second")
        self.rate_range = row((self.minimum, 1), label("to", "muted"), (self.maximum, 1))
        controls.addWidget(self.rate_range)
        self.timing_hint = label("", "muted")
        self.timing_hint.setToolTip("A full sequence counts as one cycle. The final delay is skipped after the last cycle.")
        controls.addWidget(self.timing_hint)
        return card

    def _session_card(self):
        card, controls = panel("card", 20, 12)
        self.repeat_mode = Choice([("Until stopped", "infinite"), ("Set count", "loop")])
        self.repeat_mode.currentIndexChanged.connect(self._sync)
        controls.addWidget(field("Repeat", self.repeat_mode))
        self.repeats = Number(10, "cycles", 1, (1, 999999999))
        self.repeats.setAccessibleName("Number of cycles")
        controls.addWidget(self.repeats)
        self.delay = Number(3, "sec", 1)
        controls.addWidget(field("Start delay", self.delay))
        self.delay.setToolTip("Countdown before the first action (0–60 seconds)")
        self.minimize = QCheckBox("Minimize on start")
        self.minimize.setCursor(Qt.PointingHandCursor)
        controls.addWidget(self.minimize)
        controls.addStretch()
        controls.addWidget(separator())
        controls.addWidget(row(badge("keyboard"), label("Shortcuts", "field"), None, gap=7))
        self.hotkey_btn = button("F6", handler=lambda: self._begin("hotkey"), name="key",
                                 tip="Change the start and stop shortcut")
        self.hotkey_btn.setMinimumWidth(56)
        controls.addWidget(row(label("Start / stop", "muted"), None, self.hotkey_btn))
        esc = label("Esc", "keycap")
        esc.setAlignment(Qt.AlignCenter)
        controls.addWidget(row(label("Emergency stop", "muted"), None, esc))
        return card

    def _footer(self):
        footer, controls = panel("footer", (25, 15, 25, 16), 21, horizontal=True)
        self.status = label("", "stat")
        self.dot = label("●")
        self.status_hint = label("", "caption")
        status, stack = panel(spacing=3)
        stack.addWidget(row(self.dot, self.status, None, gap=8))
        stack.addWidget(self.status_hint)
        status.setMinimumWidth(132)
        controls.addWidget(status)
        controls.addWidget(separator(True))
        self.actions, self.cycles, self.time = (label("", "stat") for _ in range(3))
        for title, value in (("Actions", self.actions), ("Cycles", self.cycles), ("Elapsed", self.time)):
            item, stack = panel(spacing=3)
            stack.addWidget(label(title, "caption"))
            stack.addWidget(value)
            item.setMinimumWidth(73)
            controls.addWidget(item)
        controls.addStretch()
        self.run = button("Start", "play", self.toggle, name="run", size=19)
        self.run.setCheckable(True)
        self.run.setFocusPolicy(Qt.NoFocus)
        controls.addWidget(self.run)
        return footer

    def _pin(self, on):
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        self.pin.setIcon(icon("pin", LILAC if on else "#D3D4E2"))
        self.show()

    def _preset(self, ms):
        self.interval.set(ms)
        self._rate()

    def _rate(self):
        try:
            ms = validate_interval(self.interval.text())
        except ValueError:
            ms = 0
        for btn, value in self.quick:
            btn.setChecked(ms == value)
        unit = "keys" if self.mode == "key" else "actions" if self.click_type.currentIndex() else "clicks"
        self.speed_label.setText(f"{1000/ms:.3g} {unit}/sec" if ms else "10–3,600,000 ms")

    def _sync(self):
        sequence = self.mode in ("sequence", "text")
        random = self.timing.index() == 1
        self.where_field.setVisible(self.mode == "click")
        self.coords.setVisible(self.mode == "click" and self.where.index() == 1)
        self.mouse_options.setVisible(self.mode in ("click", "sequence"))
        self.key_panel.setVisible(self.mode == "key")
        self.path.setVisible(self.mode == "sequence")
        self.text.setVisible(self.mode == "text")
        self.timing.group.button(0).setText("Step gaps" if sequence else "Fixed")
        self.interval_row.setVisible(not sequence and not random)
        self.presets.setVisible(not sequence and not random)
        self.timing_label.setText("Actions per second" if random else "Timing" if sequence else "Interval")
        self.rate_range.setVisible(random)
        self.timing_hint.setVisible(random or self.mode == "text")
        self.timing_hint.setText(
            "Random rates override all step gaps." if sequence and random else
            "Double-click a step to change its text or delay." if sequence else
            "A new rate is chosen after each action."
        )
        self.repeats.setVisible(self.repeat_mode.currentIndex() == 1)
        self._rate()
        self._message("")

    def plan(self):
        rates = validate_rate_range(self.minimum.text(), self.maximum.text()) if self.timing.index() else None
        interval = 100
        if not rates and self.mode in ("click", "key"):
            interval = validate_interval(self.interval.text())
        repeats = 0
        if self.repeat_mode.currentIndex():
            repeats = validate_repeat_times(self.repeats.text())
            if repeats == 0:
                raise ValueError("Choose at least one cycle or select Until stopped.")
        delay = self.delay.text()
        if not delay or not is_interval_input(delay):
            raise ValueError("Enter a start delay of 0 to 60 whole seconds.")
        position = None
        if self.mode == "click" and self.where.index():
            position = (coordinate(self.x.text()), coordinate(self.y.text()))
        if self.mode == "text" and self.text.entry.text():
            raise ValueError("Add the text to the list or clear the draft before continuing.")
        plan = Plan(
            mode=self.mode, interval_ms=interval, repeats=repeats, delay_s=int(delay), rates=rates,
            button=BUTTONS[self.mouse_button.currentIndex()], clicks=self.click_type.currentIndex() + 1,
            position=position, key=self.key, hotkey=self.hotkey,
            positions=tuple(self.path.steps) if self.mode == "sequence" else (),
            texts=tuple(self.text.steps) if self.mode == "text" else (),
        )
        plan.validate()
        return plan

    def apply_plan(self, plan):
        plan.validate()
        self.modes.select(MODES.index(plan.mode))
        self.mouse_button.setCurrentIndex(BUTTONS.index(plan.button))
        self.click_type.setCurrentIndex(plan.clicks - 1)
        self.where.select(int(plan.position is not None))
        self.x.set(plan.position[0] if plan.position else "")
        self.y.set(plan.position[1] if plan.position else "")
        self.timing.select(int(plan.rates is not None))
        self.minimum.set((plan.rates or (5, 10))[0])
        self.maximum.set((plan.rates or (5, 10))[1])
        self.interval.set(plan.interval_ms)
        self.repeat_mode.setCurrentIndex(int(bool(plan.repeats)))
        self.repeats.set(plan.repeats or 10)
        self.delay.set(plan.delay_s)
        self.key, self.hotkey = normalize_key(plan.key), normalize_key(plan.hotkey)
        self.text.entry.clear()
        for editor, steps in ((self.path, plan.positions), (self.text, plan.texts)):
            editor.steps = list(steps)
            editor.refresh()
        self._sync()
        self._end_capture()

    def _profiles_menu(self):
        menu = self.profile_menu
        menu.clear()
        menu.addAction(icon("save"), "Save profile…", self._save)
        menu.addAction(icon("reset"), "Reset to defaults", lambda: self._load(""))
        try:
            names = self.profiles.names()
        except (ValueError, OSError) as exc:
            self._message(str(exc))
            return
        if names:
            menu.addSeparator()
            menu.addAction("Load profile").setEnabled(False)
            for name in names:
                menu.addAction(name.replace("&", "&&"), lambda n=name: self._load(n))
            menu.addSeparator()
            delete = menu.addMenu(icon("trash"), "Delete profile")
            for name in names:
                delete.addAction(name.replace("&", "&&"), lambda n=name: self._delete(n))

    def _save(self):
        try:
            plan = self.plan()
            name, ok = QInputDialog.getText(
                self, "Save profile", "Name for this mode and its settings\n"
                "Text steps are saved as plain text on this computer.",
                text=self.profile_name,
            )
            name = name.strip()
            if not ok:
                return
            if name in self.profiles.names() and not self._confirm("Replace the saved profile with these settings?"):
                return
            self.profiles.save(name, plan)
            self._set_profile(name)
            self._message("")
        except (ValueError, OSError) as exc:
            self._message(str(exc))

    def _load(self, name):
        try:
            plan = self.profiles.load(name) if name else Plan()
            if (self.text.entry.text() or self.path.steps or self.text.steps) and not self._confirm(
                "Replace the current settings and all sequence steps? Unsaved changes will be lost."
            ):
                return
            self.apply_plan(plan)
            self._set_profile(name)
        except (ValueError, OSError) as exc:
            self._message(str(exc))

    def _set_profile(self, name):
        self.profile_name = name
        short = name if len(name) <= 20 else name[:18] + "…"
        self.profile_btn.setText(" " + (short.replace("&", "&&") or "Profiles"))
        self.profile_btn.setToolTip(name or "Save, load or delete a profile")

    def _confirm(self, message):
        return QMessageBox.question(self, "Profiles", message, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    def _delete(self, name):
        if not self._confirm(f"Delete the saved profile “{name}”?"):
            return
        try:
            self.profiles.delete(name)
            if self.profile_name == name:
                self._set_profile("")
        except (ValueError, OSError) as exc:
            self._message(str(exc))

    def _help(self):
        QMessageBox.information(
            self, "Using Auto Clicker",
            f"Press {key_label(self.hotkey)} to start or stop. Esc always cancels a countdown, capture or run.\n\n"
            "Move to your target window during the start delay. Clicks and keystrokes go to the active desktop. "
            "Choose Set count for a short test. A double click counts as one action.\n\n"
            "In Mouse path or Fixed point, press F8 at a location to capture it. "
            "Double-click a step to edit it. Each pass through a list counts as one cycle.\n\n"
            "Use Profiles to save the current mode on this computer. Text steps are stored in plain text.\n\n"
            "On Mac, use Fn with the function keys if needed. Allow Accessibility and Input Monitoring in "
            "System Settings → Privacy & Security, then reopen the app.",
        )

    def _connect(self):
        try:
            self.shortcuts.start()
            self.shortcuts.configure(self.hotkey)
            self.issue = self.shortcuts.health_error()
        except Exception as exc:
            self.issue = str(exc) or "Global shortcuts are unavailable."
        self._message("")
        self._render(self.runner.snapshot())

    def _message(self, message):
        text = self.issue or message
        self.notice.setText(text)
        self.notice.setVisible(bool(text))
        self.retry.setVisible(bool(self.issue))
        self.notice_bar.setVisible(bool(text))

    def _begin(self, target):
        if self.running or self.issue:
            return
        self.capture = target
        key = target in ("key", "hotkey")
        self.shortcuts.configure(self.hotkey, capturing=key)
        self._message("Press a key to assign it, or Esc to cancel." if key else
                      "Move the pointer to the target, then press F8. Esc cancels.")
        self._render(self.runner.snapshot())

    def _end_capture(self):
        self.capture = ""
        self.shortcuts.configure(self.hotkey)
        self.hotkey_btn.setText(key_label(self.hotkey).replace("&", "&&"))
        self.key_btn.setText(" " + key_label(self.key).replace("&", "&&"))
        self._message("")
        self._render(self.runner.snapshot())

    def _capture(self, key):
        if key == "esc":
            self._end_capture()
            return
        try:
            if self.capture == "hotkey":
                name = validate_hotkey(key)
                if self.mode == "key" and name == self.key:
                    raise ValueError("The toggle and repeat key must be different.")
                self.hotkey = name
            elif self.capture == "key":
                key_from_name(key)
                if key == self.hotkey:
                    raise ValueError("Choose a key other than the start/stop shortcut.")
                self.key = key
            elif key == "f8":
                x, y = self.shortcuts.position()
                if self.capture == "step":
                    self.path.append((x, y, 100))
                else:
                    self.x.set(x)
                    self.y.set(y)
            else:
                return
        except Exception as exc:
            self._end_capture()
            self._message(str(exc))
            return
        self._end_capture()

    def _shortcut(self, key):
        if self.capture:
            self._capture(key)
        elif self.running:
            if key in ("esc", self.hotkey):
                self.runner.stop()
        elif key == "f8" and (self.mode == "sequence" or self.mode == "click" and self.where.index()):
            self.capture = "step" if self.mode == "sequence" else "point"
            self._capture(key)
        elif key == self.hotkey:
            focus = QApplication.focusWidget()
            if self.isActiveWindow() and isinstance(focus, QLineEdit) and (
                len(key) == 1 or key in ("enter", "tab", "backspace", "delete")
            ):
                return
            self.toggle()

    def eventFilter(self, obj, event):
        # Avoid typing an assigned key into an editor or activating a focused
        # button as well as the global shortcut. The hook handles these keys.
        if event.type() == QEvent.KeyPress and isinstance(obj, QWidget) and obj.window() == self:
            if self.capture and not self.issue:
                return True
            if self.running and event.key() == Qt.Key_Escape:
                self.runner.stop()
                return True
        return super().eventFilter(obj, event)

    def toggle(self):
        self.run.setChecked(self.running)
        if self.capture:
            self._end_capture()
        elif self.running:
            self.runner.stop()
        elif not self.issue:
            try:
                self._message("")
                plan = self.plan()
                if self.minimize.isChecked() and not self.isMinimized():
                    self.auto_minimized = True
                    self.showMinimized()
                self.runner.start(plan)
            except (ValueError, RuntimeError) as exc:
                self._message(str(exc))
        self._render(self.runner.snapshot())

    def tick(self):
        issue = self.shortcuts.health_error()
        if issue and not self.issue:
            self.issue = issue
            self.runner.stop()
            self._end_capture()
        pending = self.shortcuts.poll()
        if not self.issue and not QApplication.activeModalWidget() and not QApplication.activePopupWidget():
            for key in pending:
                self._shortcut(key)
        self._render(self.runner.snapshot())

    def _render(self, progress):
        state = progress.state
        render_key = (state, progress.actions, progress.cycles, int(progress.elapsed),
                      math.ceil(progress.remaining), progress.error, self.capture, self.issue, self.hotkey)
        if render_key == self._last_render:
            return
        self._last_render = render_key
        self.running = state in ACTIVE
        if self.auto_minimized and not self.running:
            if self.isMinimized():
                self.showNormal()
            self.auto_minimized = False
        locked = self.running or bool(self.capture)
        for widget in (self.content, self.modes, self.profile_btn, self.help, self.pin):
            widget.setEnabled(not locked)
        self.run.setEnabled(not self.issue and state != "stopping")
        self.run.setChecked(self.running)
        self.run.setText(" Cancel" if self.capture else " Stop" if self.running else " Start")
        self.run.setIcon(icon("stop" if locked else "play", "#ffffff"))
        status = STATES.get(state, "")
        if state == "countdown":
            status = f"Starting in {math.ceil(progress.remaining)}s"
        if self.capture:
            status = "Listening"
        if self.issue:
            status = "Unavailable"
        self.status.setText(status)
        color = "#ff8190" if self.issue or state == "error" else (
            "#f8cb75" if self.capture or state == "countdown" else "#66e3b0"
        )
        self.dot.setStyleSheet(f"color: {color}")
        hotkey = key_label(self.hotkey)
        self.status_hint.setText("Check permissions" if self.issue else "Esc to cancel" if self.capture else
                                 f"{hotkey} or Esc to stop" if self.running else f"{hotkey} to start")
        self.actions.setText(f"{progress.actions:,}")
        self.cycles.setText(f"{progress.cycles:,}")
        minutes, seconds = divmod(int(progress.elapsed), 60)
        self.time.setText(f"{minutes:02d}:{seconds:02d}")
        if state == "error" and self.last_state != "error":
            self._message(progress.error)
        self.last_state = state
        self.setWindowTitle(f"{status} · Auto Clicker" if self.running else "Auto Clicker")

    def closeEvent(self, event):
        self.timer.stop()
        QApplication.instance().removeEventFilter(self)
        self.runner.close()
        self.shortcuts.close()
        super().closeEvent(event)


def create_app():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Auto Clicker")
    theme(app)
    return app


def main():
    smoke = "--smoke-test" in sys.argv
    app = create_app()
    window = ScreenClicker(smoke=smoke)
    window.show()
    if smoke:
        app.processEvents()
        if window.plan() != Plan() or app.windowIcon().isNull() or not (ASSETS / "down.svg").is_file():
            raise RuntimeError("Missing packaged resources or inconsistent defaults.")
        for i in range(len(MODES)):
            window.modes.select(i)
            app.processEvents()
        window.close()
        return 0
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
