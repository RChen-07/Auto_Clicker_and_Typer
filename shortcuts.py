"""Global controls. Only a shortcut or the explicitly requested key reaches the UI."""

import sys
import threading
from collections import deque

from pynput import keyboard

from engine import mouse_controller, normalize_key, validate_hotkey


class _MacTap:
    """Run pynput's listen-only event tap on the application's main run loop.

    The stock 1.8.2 listener thread also loads the keyboard layout with Carbon
    on that thread, which can crash a Qt app on macOS. The event tap itself
    decodes keys directly from the events and needs no layout initialization.
    """

    def __init__(self, listener: keyboard.Listener):
        self.listener = listener
        self.tap = self.source = None

    def start(self) -> None:
        import CoreFoundation as cf
        import HIServices
        import Quartz

        if not HIServices.AXIsProcessTrusted():
            raise PermissionError(
                "Allow this app in System Settings → Privacy & Security → "
                "Accessibility, then reopen it."
            )
        # Checking the actual tap also handles systems where Accessibility
        # already grants event access without a separate Input Monitoring entry.
        self.tap = self.listener._create_event_tap()
        if self.tap is None:
            raise PermissionError(
                "Allow this app in System Settings → Privacy & Security → "
                "Input Monitoring, then reopen it."
            )
        self.source = cf.CFMachPortCreateRunLoopSource(None, self.tap, 0)
        if self.source is None:
            raise RuntimeError("Could not connect global shortcuts to macOS.")
        cf.CFRunLoopAddSource(cf.CFRunLoopGetMain(), self.source, cf.kCFRunLoopCommonModes)
        Quartz.CGEventTapEnable(self.tap, True)

    def is_alive(self) -> bool:
        import Quartz

        return self.tap is not None and Quartz.CGEventTapIsEnabled(self.tap)

    def stop(self) -> None:
        import CoreFoundation as cf

        if self.source is not None:
            cf.CFRunLoopRemoveSource(
                cf.CFRunLoopGetMain(), self.source, cf.kCFRunLoopCommonModes
            )
            self.source = None
        if self.tap is not None:
            cf.CFMachPortInvalidate(self.tap)
            self.tap = None


class Shortcuts:
    """Call public methods on the UI thread. Poll instead of calling UI from a hook."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._listener = None
        self._hotkey = "f6"
        self._held: set[int | str] = set()
        self._pending: deque[str] = deque(maxlen=32)
        self._capturing = self._captured = False
        self._error = ""

    def configure(self, hotkey: str, capturing: bool = False) -> None:
        """Arm a single key assignment, or resume normal shortcut handling."""
        hotkey = validate_hotkey(hotkey)
        with self._lock:
            if self._capturing or capturing or hotkey != self._hotkey:
                self._pending.clear()
            self._hotkey = hotkey
            self._capturing = capturing
            self._captured = False
            # Keep held keys until key-up so the assigned key can't start a run.

    def start(self) -> None:
        if self._listener is not None:
            if self._listener.is_alive():
                return
            self.close()

        def press(key, injected=False):
            if not injected:
                self._handle(listener, key, True)

        def release(key, injected=False):
            if not injected:
                self._handle(listener, key, False)

        self._error = ""
        try:
            listener = keyboard.Listener(on_press=press, on_release=release)
            if sys.platform == "darwin":
                listener = _MacTap(listener)
            self._listener = listener
            # Listener.wait() can block forever if hook initialization fails.
            listener.start()
        except Exception as exc:
            self._error = str(exc) or "Unable to start global shortcuts."
            self.close()
            raise

    def _handle(self, listener, key, pressed: bool) -> None:
        if key is None:
            return
        raw = key.char if isinstance(key, keyboard.KeyCode) else key.name
        name = normalize_key(raw) if raw else None
        # The character can change between down and up, e.g. releasing Shift
        # before releasing a symbol. Prefer the physical key for de-bouncing.
        vk = getattr(key, "vk", None)
        identity = vk if vk is not None else name
        with self._lock:
            if listener is not self._listener:
                return
            if not pressed:
                self._held.discard(identity)
                return
            if not name or identity in self._held or self._captured:
                return
            if self._capturing:
                self._captured = True
            elif name not in (self._hotkey, "esc", "f8"):
                return
            self._held.add(identity)
            self._pending.append(name)

    def poll(self) -> list[str]:
        with self._lock:
            pending = list(self._pending)
            self._pending.clear()
            return pending

    @staticmethod
    def position() -> tuple[int, int]:
        x, y = mouse_controller().position
        return round(x), round(y)

    def health_error(self) -> str:
        if self._error:
            return self._error
        if self._listener is None or not self._listener.is_alive():
            return "Global shortcuts are unavailable. Reopen the app to reconnect."
        return ""

    def close(self) -> None:
        with self._lock:
            listener, self._listener = self._listener, None
            self._held.clear()
            self._pending.clear()
            self._capturing = self._captured = False
        if listener is not None:
            listener.stop()
