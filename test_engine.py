"""No real input devices are created or used by these tests."""

import sys
import threading
import time
import unittest
from dataclasses import FrozenInstanceError
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from pynput import keyboard, mouse

from engine import (
    Plan, Runner, Snapshot, mouse_controller, validate_gap, validate_hotkey, validate_interval,
    validate_rate, validate_repeat_times,
)


class PlanTests(unittest.TestCase):
    def test_snapshot_and_plan_are_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            Plan().mode = "key"
        with self.assertRaises(FrozenInstanceError):
            Snapshot().actions = 2

    def test_invalid_pasted_values_are_rejected(self):
        for validate in (validate_repeat_times, validate_interval, validate_gap, validate_rate):
            for value in ("+10", "10 ", "1_0", "1e1", "１０", "", "."):
                with self.subTest(validate=validate, value=value), self.assertRaises(ValueError):
                    validate(value)

    def test_reject_invalid_fields_including_inactive_settings(self):
        for values in (
            dict(mode="missing"), dict(mode="text"), dict(mode="sequence"),
            dict(delay_s=-1), dict(delay_s=61), dict(delay_s=5.0),
            dict(interval_ms=0), dict(interval_ms="10"), dict(repeats=-1),
            dict(repeats=True), dict(rates=(10, 9)), dict(rates=(0, 1)),
            dict(rates=(False, True)), dict(rates=(1, float("nan"))),
            dict(rates=(1,)), dict(clicks=True), dict(clicks=3), dict(button="other"),
            dict(position=(0,)), dict(position=(0, 2**32)), dict(position=(0.0, 1)),
            dict(positions=((23, 12, -1),)), dict(positions=[(0, 1, 2)]),
            dict(positions=([0, 1, 2],)), dict(texts=(("a", None),)),
            dict(texts=((3, 45),)), dict(texts=(("", 0),)), dict(key="unknown"),
        ):
            with self.subTest(**values), self.assertRaises(ValueError):
                Plan(**values).validate()

    def test_reserved_and_conflicting_shortcuts(self):
        self.assertEqual(validate_hotkey("Space"), " ")
        for name in ("esc", "Escape", "F8", "invalid", "", "\x1b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_hotkey(name)
        for key in ("F6", "Escape"):
            with self.assertRaises(ValueError):
                Plan(mode="key", key=key).validate()
        for name, text in (("return", None), ("Tab", "\t"), ("A", "abc"), ("Space", "a b")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Plan(mode="text", hotkey=name, texts=((text, 10),)).validate()
        Plan(mode="click", hotkey="a", key="a", texts=(("abc", 10),)).validate()


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.mouse = Mock(position=(10, 20))
        self.keyboard = Mock()
        self.runner = Runner(self.mouse, self.keyboard)
        self.addCleanup(self.runner.close)

    def wait_for(self, state):
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            snapshot = self.runner.snapshot()
            if snapshot.state == state:
                return snapshot
            time.sleep(0.002)
        self.fail(f"Expected {state}, got {self.runner.snapshot()}")

    def test_countdown_can_stop_and_restart_without_stale_input(self):
        self.assertEqual(self.runner.snapshot(), Snapshot())
        self.runner.start(Plan(delay_s=60))
        snap = self.runner.snapshot()
        self.assertEqual(snap.state, "countdown")
        self.assertGreater(snap.remaining, 0)
        self.assertEqual(snap.elapsed, 0)
        self.runner.stop()
        self.assertEqual(self.wait_for("stopped").remaining, 0)
        self.mouse.click.assert_not_called()
        self.runner.start(Plan(delay_s=0, repeats=1, clicks=2, button="right"))
        snap = self.wait_for("complete")
        self.assertEqual((snap.actions, snap.cycles), (1, 1))
        self.mouse.click.assert_called_once_with(mouse.Button.right, 2)
        self.assertEqual(self.runner.snapshot(), snap)

    def test_cannot_overlap_an_in_flight_click_during_stop(self):
        entered, released = threading.Event(), threading.Event()
        self.mouse.click.side_effect = lambda *_: (entered.set(), released.wait(2))
        self.addCleanup(released.set)
        self.runner.start(Plan(delay_s=0, interval_ms=10))
        self.assertTrue(entered.wait(1))
        with self.assertRaises(RuntimeError):
            self.runner.start(Plan())
        self.runner.stop()
        self.assertEqual(self.runner.snapshot().state, "stopping")
        with self.assertRaises(RuntimeError):
            self.runner.start(Plan())
        released.set()
        self.assertEqual(self.wait_for("stopped").actions, 1)
        self.runner.start(Plan(delay_s=0, repeats=2, interval_ms=10))
        self.assertEqual(self.wait_for("complete").actions, 2)
        self.assertEqual(self.mouse.click.call_count, 3)

    def test_unreachable_target_never_clicks_wrong_location(self):
        class DisconnectedMouse:
            click = Mock()
            position = property(lambda self: (0, 0), lambda self, point: None)

        self.runner = Runner(DisconnectedMouse(), self.keyboard)
        self.addCleanup(self.runner.close)
        self.runner.start(Plan(position=(500, 500), delay_s=0))
        self.assertIn("Cannot reach", self.wait_for("error").error)
        DisconnectedMouse.click.assert_not_called()

    def test_fixed_point_waits_until_pointer_has_arrived(self):
        class SlowMouse:
            click = Mock()
            readings = iter([(10, 10), (-100, 125)])
            position = property(lambda self: next(self.readings),
                                lambda self, point: setattr(self, "requested", point))

        device = SlowMouse()
        self.runner = Runner(device, self.keyboard)
        self.addCleanup(self.runner.close)
        self.runner.start(Plan(position=(-100, 125), repeats=1, delay_s=0))
        self.wait_for("complete")
        self.assertEqual(device.requested, (-100, 125))
        device.click.assert_called_once_with(mouse.Button.left, 1)

    def test_mac_pointer_reads_use_quartz_coordinates(self):
        class FakeController:
            position = property(lambda self: self._position_get())

        quartz = Mock()
        quartz.CGEventGetLocation.return_value = SimpleNamespace(x=-42, y=102.5)
        with patch("engine.sys", SimpleNamespace(platform="darwin")), \
                patch("engine.mouse.Controller", FakeController), \
                patch.dict(sys.modules, Quartz=quartz):
            self.assertEqual(mouse_controller().position, (-42, 102.5))
        quartz.CGEventGetLocation.assert_called_once_with(quartz.CGEventCreate.return_value)

    def test_sequence_moves_repeats_and_overrides_gaps_with_random_rate(self):
        emitted = []
        self.mouse.click.side_effect = lambda *args: emitted.append((self.mouse.position, *args))
        self.runner.start(Plan(mode="sequence", button="middle", clicks=2, delay_s=0,
                               positions=((-45, 12, 0), (0, 32, 3600000)),
                               rates=(100, 100), repeats=2))
        snap = self.wait_for("complete")
        self.assertEqual((snap.actions, snap.cycles), (4, 2))
        self.assertEqual(emitted, [
            ((-45, 12), mouse.Button.middle, 2), ((0, 32), mouse.Button.middle, 2)
        ] * 2)

    def test_zero_gap_cycles_are_paced(self):
        self.runner.start(Plan(mode="sequence", positions=((0, 0, 0),), delay_s=0, repeats=4))
        snap = self.wait_for("complete")
        self.assertGreaterEqual(snap.elapsed, 0.025)

    def test_close_stops_during_gap_without_counting_partial_cycle(self):
        sent = threading.Event()
        self.mouse.click.side_effect = lambda *_: sent.set()
        self.runner.start(Plan(mode="sequence", delay_s=0, positions=((0, 0, 3600000), (3, 4, 0))))
        self.assertTrue(sent.wait(1))
        self.runner.close()
        snap = self.runner.snapshot()
        self.assertEqual((snap.state, snap.actions, snap.cycles), ("stopped", 1, 0))
        self.mouse.click.assert_called_once()
        with self.assertRaises(RuntimeError):
            self.runner.start(Plan())

    def test_text_steps_enter_and_no_delay_after_final_step(self):
        self.runner.start(Plan(mode="text", delay_s=0, repeats=1,
                               texts=(("A\r\nB", 0), (None, 0), ("行", 3600000))))
        snap = self.wait_for("complete")
        self.assertEqual((snap.actions, snap.cycles), (3, 1))
        self.assertEqual(self.keyboard.mock_calls, [
            call.type("A"), call.type("\n"), call.type("B"),
            call.press(keyboard.Key.enter), call.release(keyboard.Key.enter), call.type("行")
        ])

    def test_cancellation_interrupts_long_text_between_characters(self):
        self.keyboard.type.side_effect = lambda char: self.runner.stop()
        self.runner.start(Plan(mode="text", delay_s=0, texts=(("a" * 9999, 0),)))
        snap = self.wait_for("stopped")
        self.assertEqual((snap.actions, snap.cycles), (0, 0))
        self.keyboard.type.assert_called_once_with("a")

    def test_failure_visible_and_next_run_clears_error(self):
        self.mouse.click.side_effect = OSError("Driver unavailable")
        self.runner.start(Plan(delay_s=0))
        snap = self.wait_for("error")
        self.assertEqual((snap.error, snap.actions), ("Driver unavailable", 0))
        self.runner.start(Plan(mode="key", key="Enter", delay_s=0, repeats=1))
        self.assertEqual(self.wait_for("complete").error, "")
        self.assertEqual(self.keyboard.mock_calls, [
            call.press(keyboard.Key.enter), call.release(keyboard.Key.enter)
        ])

    def test_keyboard_controller_constructed_on_calling_thread(self):
        self.runner = Runner(self.mouse)
        self.addCleanup(self.runner.close)
        caller = threading.get_ident()
        thread_ids = []

        def factory():
            thread_ids.append(threading.get_ident())
            return self.keyboard

        with patch("engine.keyboard.Controller", side_effect=factory):
            self.runner.start(Plan(mode="key", delay_s=0, repeats=1))
            self.wait_for("complete")
        self.assertEqual(thread_ids, [caller])


if __name__ == "__main__":
    unittest.main()
