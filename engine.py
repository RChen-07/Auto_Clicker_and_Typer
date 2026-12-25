"""Validation and cancellable playback, independent of the desktop UI."""

from __future__ import annotations

import random
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from pynput import keyboard, mouse


MIN_INTERVAL_MS = 10
MAX_INTERVAL_MS = 3_600_000
MIN_RATE_CPS = 0.01
MAX_RATE_CPS = 100.0
ClickStep = tuple[int, int, int]
KeyboardTarget = str | keyboard.Key | keyboard.KeyCode
KeyboardStep = tuple[KeyboardTarget, int]
Point = tuple[int, int]

KEY_ALIASES = {
    "control_l": "ctrl_l",
    "control_r": "ctrl_r",
    "return": "enter",
    "escape": "esc",
    "space": " ",
    "exclam": "!",
    "quotedbl": '"',
    "numbersign": "#",
    "dollar": "$",
    "percent": "%",
    "ampersand": "&",
    "apostrophe": "'",
    "parenleft": "(",
    "parenright": ")",
    "asterisk": "*",
    "plus": "+",
    "comma": ",",
    "minus": "-",
    "period": ".",
    "slash": "/",
    "colon": ":",
    "semicolon": ";",
    "less": "<",
    "equal": "=",
    "greater": ">",
    "question": "?",
    "at": "@",
    "bracketleft": "[",
    "backslash": "\\",
    "bracketright": "]",
    "asciicircum": "^",
    "underscore": "_",
    "grave": "`",
    "braceleft": "{",
    "bar": "|",
    "braceright": "}",
    "asciitilde": "~",
}


def normalize_key(key_name: str) -> str:
    if not isinstance(key_name, str):
        raise ValueError("Choose a keyboard key.")
    normalized = key_name.lower()
    return KEY_ALIASES.get(normalized, normalized)


def key_from_name(key_name: str) -> keyboard.Key | keyboard.KeyCode:
    normalized = normalize_key(key_name)
    if len(normalized) == 1 and normalized.isprintable():
        return keyboard.KeyCode.from_char(normalized)
    key = keyboard.Key.__members__.get(normalized)
    if key is None:
        raise ValueError(f"Unsupported keyboard key: {key_name}")
    return key


def validate_hotkey(name: str) -> str:
    normalized = normalize_key(name)
    if normalized in ("esc", "f8"):
        raise ValueError("Esc stops playback and F8 captures a position. Choose another hotkey.")
    key_from_name(normalized)
    return normalized


def is_interval_input(value: str) -> bool:
    return not value or value.isascii() and value.isdigit()


def is_repeat_input(value: str) -> bool:
    return is_interval_input(value)


def is_rate_input(value: str) -> bool:
    return value.count(".") <= 1 and is_interval_input(value.replace(".", ""))


def _whole_number(value: str, field: str) -> int:
    if isinstance(value, str) and is_interval_input(value):
        try:
            return int(value)
        except ValueError:
            pass
    raise ValueError(f"Enter a whole number for {field}.")


def validate_repeat_times(value: str) -> int:
    return _whole_number(value, "repeats (0 means unlimited)")


def has_reached_repeat_limit(completed_repeats: int, repeat_times: int) -> bool:
    return repeat_times > 0 and completed_repeats >= repeat_times


def _check_rate(rate: float) -> float:
    if type(rate) not in (float, int) or not MIN_RATE_CPS <= rate <= MAX_RATE_CPS:
        raise ValueError(f"Rate must be {MIN_RATE_CPS:g} to {MAX_RATE_CPS:g} actions per second.")
    return rate


def validate_rate(value: str) -> float:
    if not isinstance(value, str) or not is_rate_input(value) or value in ("", "."):
        raise ValueError("Enter a number of actions per second.")
    return _check_rate(float(value))


def _check_rates(minimum: float, maximum: float) -> tuple[float, float]:
    if _check_rate(minimum) > _check_rate(maximum):
        raise ValueError("Minimum rate cannot be greater than maximum rate.")
    return minimum, maximum


def validate_rate_range(minimum: str, maximum: str) -> tuple[float, float]:
    return _check_rates(validate_rate(minimum), validate_rate(maximum))


def random_rate_interval_seconds(
    rate_range: tuple[float, float],
    choose_rate: Callable[[float, float], float] | None = None,
) -> float:
    return 1 / (choose_rate or random.uniform)(*rate_range)


def action_interval_seconds(
    fallback_seconds: float,
    rate_range: tuple[float, float] | None,
    choose_rate: Callable[[float, float], float] | None = None,
) -> float:
    if rate_range is None:
        return fallback_seconds
    return random_rate_interval_seconds(rate_range, choose_rate)


def _check_gap(value: int, minimum: int = 0) -> int:
    if type(value) is not int or not minimum <= value <= MAX_INTERVAL_MS:
        field = "Interval" if minimum else "Step gap"
        raise ValueError(f"{field} must be {minimum} to {MAX_INTERVAL_MS:,} ms.")
    return value


def validate_interval(value: str) -> int:
    return _check_gap(_whole_number(value, "the interval"), MIN_INTERVAL_MS)


def validate_gap(value: str) -> int:
    return _check_gap(_whole_number(value, "the step gap"))


def send_keyboard_input(target: KeyboardTarget, controller: keyboard.Controller) -> None:
    if isinstance(target, str):
        controller.type(target)
    else:
        controller.press(target)
        controller.release(target)


def run_sequence_cycle(
    steps: tuple[ClickStep, ...],
    click_at: Callable[[int, int], None],
    wait: Callable[[float], bool],
    wait_after_last: bool = True,
) -> bool:
    for index, (x, y, gap_ms) in enumerate(steps):
        click_at(x, y)
        if (index < len(steps) - 1 or wait_after_last) and wait(gap_ms / 1000):
            return False
    return True


def run_keyboard_sequence_cycle(
    steps: tuple[KeyboardStep, ...],
    send_input: Callable[[KeyboardTarget], None],
    wait: Callable[[float], bool],
    wait_after_last: bool = True,
) -> bool:
    for index, (target, gap_ms) in enumerate(steps):
        send_input(target)
        if (index < len(steps) - 1 or wait_after_last) and wait(gap_ms / 1000):
            return False
    return True


def _check_point(point: Point) -> None:
    if not isinstance(point, tuple) or len(point) != 2 or any(
        type(n) is not int or not -(2**31) <= n < 2**31 for n in point
    ):
        raise ValueError("Choose a screen position with integer X and Y coordinates.")


@dataclass(frozen=True)
class Plan:
    """A complete, immutable snapshot of the controls for one run."""

    mode: str = "click"
    interval_ms: int = 100
    repeats: int = 0
    delay_s: int = 3
    rates: tuple[float, float] | None = None
    button: str = "left"
    clicks: int = 1
    position: Point | None = None
    key: str = "a"
    positions: tuple[ClickStep, ...] = ()
    texts: tuple[tuple[str | None, int], ...] = ()
    hotkey: str = "f6"

    def validate(self) -> None:
        if self.mode not in ("click", "sequence", "key", "text"):
            raise ValueError("Choose an automation mode.")
        _check_gap(self.interval_ms, MIN_INTERVAL_MS)
        if type(self.repeats) is not int or self.repeats < 0:
            raise ValueError("Enter a whole number of repeats (0 means unlimited).")
        if type(self.delay_s) is not int or not 0 <= self.delay_s <= 60:
            raise ValueError("Start delay must be 0 to 60 whole seconds.")
        if self.rates is not None:
            if not isinstance(self.rates, tuple) or len(self.rates) != 2:
                raise ValueError("Choose a minimum and maximum rate.")
            _check_rates(*self.rates)
        if self.button not in ("left", "middle", "right"):
            raise ValueError("Choose the left, middle or right mouse button.")
        if type(self.clicks) is not int or self.clicks not in (1, 2):
            raise ValueError("Choose a single or double click.")
        if self.position is not None:
            _check_point(self.position)
        if not isinstance(self.positions, tuple) or (self.mode == "sequence" and not self.positions):
            raise ValueError("Add at least one position to the sequence.")
        for step in self.positions:
            if not isinstance(step, tuple) or len(step) != 3:
                raise ValueError("Each position needs X, Y and a step gap.")
            _check_point(step[:2])
            _check_gap(step[2])

        hotkey = validate_hotkey(self.hotkey)
        key = key_from_name(self.key)
        if self.mode == "key" and key in (keyboard.Key.esc, key_from_name(hotkey)):
            raise ValueError("Choose a repeat key other than Esc or the start/stop hotkey.")
        if not isinstance(self.texts, tuple) or (self.mode == "text" and not self.texts):
            raise ValueError("Add at least one text or Enter step.")
        triggers = {"enter": "\r\n", "tab": "\t"}.get(hotkey, hotkey if len(hotkey) == 1 else "")
        for step in self.texts:
            if not isinstance(step, tuple) or len(step) != 2:
                raise ValueError("Each text step needs text or Enter and a step gap.")
            text, gap = step
            _check_gap(gap)
            if text is not None and (not isinstance(text, str) or not text):
                raise ValueError("Text steps cannot be empty.")
            if self.mode == "text":
                characters = text if text is not None else "\n"
                if any(c in characters.lower() for c in triggers):
                    raise ValueError("This text uses your start/stop hotkey. Choose another hotkey.")


@dataclass(frozen=True)
class Snapshot:
    state: str = "idle"
    actions: int = 0
    cycles: int = 0
    elapsed: float = 0.0
    remaining: float = 0.0
    error: str = ""


def mouse_controller() -> mouse.Controller:
    if sys.platform != "darwin":
        return mouse.Controller()

    from Quartz import CGEventCreate, CGEventGetLocation

    class QuartzMouse(mouse.Controller):
        def _position_get(self):
            # Use the same global display coordinates as the mouse events.
            # Combining AppKit points with pixel heights can offset Retina clicks.
            point = CGEventGetLocation(CGEventCreate(None))
            return point.x, point.y

    return QuartzMouse()


def _move_to(controller: mouse.Controller, point: Point, cancel: threading.Event) -> None:
    controller.position = point
    # Posting a mouse move can be asynchronous on macOS. Never click the old
    # location if the destination is unreachable (e.g. an unplugged monitor).
    deadline = time.monotonic() + 0.1
    while not cancel.is_set():
        location = controller.position
        if location and tuple(map(round, location)) == point:
            return
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Cannot reach {point}. Check your displays and input permissions.")
        cancel.wait(0.002)


class Runner:
    """At most one worker emits input. The UI polls snapshots at its own pace."""

    def __init__(self, mouse_controller=None, keyboard_controller=None):
        self._mouse = mouse_controller
        self._keyboard = keyboard_controller
        self._lock = threading.Lock()
        self._closed = False
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._state = "idle"
        self._actions = self._cycles = 0
        self._start_at = self._end_at = 0.0
        self._error = ""

    def snapshot(self) -> Snapshot:
        with self._lock:
            now = time.monotonic()
            remaining = max(0.0, self._start_at - now) if self._state == "countdown" else 0.0
            end = now if self._state in ("running", "stopping") else self._end_at
            elapsed = max(0.0, end - self._start_at)
            return Snapshot(self._state, self._actions, self._cycles, elapsed, remaining, self._error)

    def start(self, plan: Plan) -> None:
        plan.validate()
        with self._lock:
            if self._closed:
                raise RuntimeError("Playback is closed.")
            if self._state in ("countdown", "running", "stopping"):
                raise RuntimeError("Stop the current run before starting another.")
            self._cancel = threading.Event()
            self._actions = self._cycles = 0
            self._error = ""
            self._state = "countdown" if plan.delay_s else "running"
            self._start_at = time.monotonic() + plan.delay_s
            try:
                # macOS keyboard layout APIs must be initialized on the UI thread.
                if plan.mode in ("click", "sequence"):
                    device = self._mouse if self._mouse is not None else mouse_controller()
                else:
                    device = self._keyboard if self._keyboard is not None else keyboard.Controller()
                worker = threading.Thread(target=self._run, args=(plan, device), daemon=True)
                worker.start()
                self._thread = worker
            except Exception as error:
                self._finish("error", error)

    def stop(self) -> None:
        with self._lock:
            if self._state in ("countdown", "running"):
                self._state = "stopping"
                self._cancel.set()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            worker = self._thread
        self.stop()
        if worker and worker is not threading.current_thread():
            worker.join(timeout=1.0)

    def _finish(self, state: str, error: Exception | None = None) -> None:
        # Caller holds the lock; a new run can start only after this transition.
        self._end_at = time.monotonic()
        self._state = state
        if error is not None:
            self._error = str(error) or type(error).__name__

    def _run(self, plan: Plan, device) -> None:
        try:
            if not self._cancel.wait(max(0.0, self._start_at - time.monotonic())):
                with self._lock:
                    if not self._cancel.is_set():
                        self._state = "running"
                self._play(plan, device)
        except Exception as error:
            with self._lock:
                self._finish("error", error)
        else:
            with self._lock:
                self._finish("stopped" if self._cancel.is_set() else "complete")

    def _play(self, plan: Plan, device) -> None:
        is_mouse = plan.mode in ("click", "sequence")
        if is_mouse:
            button = mouse.Button[plan.button]
            if plan.mode == "click":
                steps = ((plan.position, plan.interval_ms),)
            else:
                steps = tuple(((x, y), gap) for x, y, gap in plan.positions)
        elif plan.mode == "key":
            steps = ((key_from_name(plan.key), plan.interval_ms),)
        else:
            steps = tuple(
                (keyboard.Key.enter if text is None else text.replace("\r\n", "\n"), gap)
                for text, gap in plan.texts
            )
        cancel = self._cancel
        while not cancel.is_set():
            cycle_start = time.monotonic()
            for index, (target, gap) in enumerate(steps):
                if cancel.is_set():
                    return
                if is_mouse:
                    if target is not None:
                        _move_to(device, target, cancel)
                        if cancel.is_set():
                            return
                    device.click(button, plan.clicks)
                elif isinstance(target, str):
                    for character in target:
                        if cancel.is_set():
                            return
                        device.type(character)
                else:
                    send_keyboard_input(target, device)

                last = index == len(steps) - 1
                with self._lock:
                    self._actions += 1
                    if last:
                        self._cycles += 1
                        if has_reached_repeat_limit(self._cycles, plan.repeats):
                            return
                delay = action_interval_seconds(gap / 1000, plan.rates)
                if last:
                    # Permit zero gaps within a sequence, but never busy-loop it.
                    delay = max(delay, MIN_INTERVAL_MS / 1000 - (time.monotonic() - cycle_start))
                if cancel.wait(delay):
                    return
