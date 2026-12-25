"""Exercise the input boundary without installing a hook or sending real events."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pynput.keyboard import Key, KeyCode, Listener

from shortcuts import Shortcuts


class BackendTests(unittest.TestCase):
    @patch("shortcuts.sys", SimpleNamespace(platform="win32"))
    @patch.object(Listener, "start")
    def test_pynput_callback_signatures(self, _start):
        # Exercise pynput's own argument wrapping without starting its thread.
        controls = Shortcuts()
        self.addCleanup(controls.close)
        controls.start()
        listener = controls._listener
        listener.on_press(Key.f6, True)
        listener.on_release(Key.f6, True)
        listener.on_press(Key.f8, False)
        self.assertEqual(controls.poll(), ["f8"])

    @unittest.skipUnless(sys.platform == "darwin", "macOS frameworks")
    def test_mac_event_tap_bindings_available(self):
        import CoreFoundation as cf
        import HIServices
        import Quartz

        for item in (
            Listener._create_event_tap,
            HIServices.AXIsProcessTrusted,
            Quartz.CGEventTapEnable,
            Quartz.CGEventTapIsEnabled,
            cf.CFRunLoopGetMain,
            cf.CFMachPortCreateRunLoopSource,
            cf.CFRunLoopAddSource,
            cf.CFRunLoopRemoveSource,
            cf.CFMachPortInvalidate,
        ):
            self.assertTrue(callable(item))


class ShortcutTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("shortcuts.sys", SimpleNamespace(platform="win32")))
        self.factory = self.enterContext(patch("shortcuts.keyboard.Listener"))
        self.listener = self.factory.return_value
        self.controls = Shortcuts()
        self.addCleanup(self.controls.close)
        self.controls.start()
        self.press = self.factory.call_args.kwargs["on_press"]
        self.release = self.factory.call_args.kwargs["on_release"]

    def test_only_physical_shortcuts_once_per_press(self):
        self.press(None)
        self.press(KeyCode.from_vk(3))
        self.press(KeyCode.from_char("a"))
        self.press(Key.f8, True)
        self.press(Key.f6)
        self.release(Key.f6, True)
        self.press(Key.f6)
        self.press(Key.esc)
        self.press(Key.f8)
        self.release(Key.f6)
        self.press(Key.f6)
        self.assertEqual(self.controls.poll(), ["f6", "esc", "f8", "f6"])
        self.assertEqual(self.controls.poll(), [])

    def test_assignment_delivers_one_key_and_cannot_start_runs_by_auto_repeat(self):
        self.press(Key.f6)
        self.controls.configure("f6", capturing=True)
        self.press(Key.enter, True)
        self.press(KeyCode.from_char("A"))
        self.press(Key.f8)
        self.assertEqual(self.controls.poll(), ["a"])
        self.controls.configure("A")
        self.press(KeyCode.from_char("a"))
        self.release(KeyCode.from_char("a"))
        self.assertEqual(self.controls.poll(), [])
        self.press(KeyCode.from_char("a"))
        self.assertEqual(self.controls.poll(), ["a"])

    def test_shifted_symbol_releases_by_virtual_key(self):
        self.controls.configure("!")
        self.press(KeyCode.from_char("!", vk=49))
        self.release(KeyCode.from_char("1", vk=49))
        self.press(KeyCode.from_char("!", vk=49))
        self.assertEqual(self.controls.poll(), ["!", "!"])

    def test_close_and_restart_discard_pending_and_late_callbacks(self):
        self.controls.start()
        self.listener.start.assert_called_once()
        self.press(Key.f8)
        self.controls.close()
        self.controls.close()
        self.listener.stop.assert_called_once()
        self.factory.return_value = Mock()
        self.controls.start()
        self.press(Key.f6)
        self.assertEqual(self.controls.poll(), [])
        self.factory.call_args.kwargs["on_press"](Key.f6)
        self.assertEqual(self.controls.poll(), ["f6"])

    def test_dead_or_failed_hook_reported_and_retryable(self):
        self.listener.is_alive.return_value = False
        self.assertTrue(self.controls.health_error())
        self.listener.start.side_effect = OSError("Unavailable")
        with self.assertRaises(OSError):
            self.controls.start()
        self.assertEqual(self.controls.health_error(), "Unavailable")
        self.factory.return_value = Mock()
        self.controls.start()
        self.assertEqual(self.controls.health_error(), "")

    @patch("shortcuts.mouse_controller")
    def test_position_preserves_negative_coordinates(self, controller):
        controller.return_value.position = (-40.25, 123.875)
        self.assertEqual(self.controls.position(), (-40, 124))


class MacShortcutTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("shortcuts.sys", SimpleNamespace(platform="darwin")))
        self.listener = self.enterContext(patch("shortcuts.keyboard.Listener")).return_value
        self.ax, self.quartz, self.cf = Mock(), Mock(), Mock()
        self.enterContext(
            patch.dict(sys.modules, HIServices=self.ax, Quartz=self.quartz, CoreFoundation=self.cf)
        )
        self.controls = Shortcuts()
        self.addCleanup(self.controls.close)

    def test_mac_permissions_checked_before_monitoring(self):
        self.ax.AXIsProcessTrusted.return_value = False
        with self.assertRaisesRegex(PermissionError, "Accessibility"):
            self.controls.start()
        self.listener._create_event_tap.assert_not_called()
        self.ax.AXIsProcessTrusted.return_value = True
        self.listener._create_event_tap.return_value = None
        with self.assertRaisesRegex(PermissionError, "Input Monitoring"):
            self.controls.start()
        self.assertIn("Input Monitoring", self.controls.health_error())
        self.cf.CFRunLoopAddSource.assert_not_called()

    def test_mac_tap_runs_on_main_loop_reports_failure_and_detaches(self):
        self.controls.start()
        self.listener.start.assert_not_called()
        self.cf.CFRunLoopAddSource.assert_called_once_with(
            self.cf.CFRunLoopGetMain.return_value,
            self.cf.CFMachPortCreateRunLoopSource.return_value,
            self.cf.kCFRunLoopCommonModes,
        )
        self.assertEqual(self.controls.health_error(), "")
        self.quartz.CGEventTapIsEnabled.return_value = False
        self.assertTrue(self.controls.health_error())
        self.controls.close()
        self.cf.CFRunLoopRemoveSource.assert_called_once()
        self.cf.CFMachPortInvalidate.assert_called_once_with(
            self.listener._create_event_tap.return_value
        )
