"""Exercise the actual Qt controls with fake devices and no system hook."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from app import Plan, Profiles, Runner, ScreenClicker, Snapshot, create_app


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.profiles = Profiles(Path(directory) / "profiles.json")
        self.controls = Mock()
        self.controls.health_error.return_value = ""
        self.controls.poll.return_value = []
        self.runner = Mock()
        self.runner.snapshot.return_value = Snapshot()
        self.win = ScreenClicker(shortcuts=self.controls, runner=self.runner, profiles=self.profiles)
        self.addCleanup(self.win.close)
        self.win.timer.stop()
        self.win.show()
        self.app.processEvents()

    def press(self, *keys):
        self.controls.poll.return_value = list(keys)
        self.win.tick()
        self.controls.poll.return_value = []

    def test_all_modes_round_trip_including_negative_coordinates_and_enter(self):
        for plan in (
            Plan(), Plan(position=(-200, 100), repeats=3, interval_ms=120, clicks=2),
            Plan(mode="key", key=" ", delay_s=5, hotkey="f5"),
            Plan(mode="sequence", positions=((1, 2, 300), (-50, 280, 0)), button="right", clicks=2),
            Plan(mode="text", texts=(("Hi", 150), (None, 10)), repeats=4, rates=(3.5, 8)),
        ):
            with self.subTest(plan=plan):
                self.win.apply_plan(plan)
                self.assertEqual(self.win.plan(), plan)
                self.win.run.click()
                self.runner.start.assert_called_with(plan)

    def test_quick_interval_and_invalid_input(self):
        self.win.quick[2][0].click()
        self.assertEqual(self.win.plan().interval_ms, 250)
        self.win.interval.set("bad")
        self.win.run.click()
        self.runner.start.assert_not_called()
        self.assertTrue(self.win.notice.isVisible())
        self.win.timing.select(1)
        self.assertEqual(self.win.plan().rates, (5, 10))
        self.win.repeat_mode.setCurrentIndex(1)
        self.win.repeats.set(0)
        with self.assertRaises(ValueError):
            self.win.plan()
        self.win.repeats.set(2)
        self.win.delay.set("1.5")
        with self.assertRaises(ValueError):
            self.win.plan()

    def test_capture_cancel_reassignment_and_shortcut_conflict(self):
        self.win.hotkey_btn.click()
        self.assertFalse(self.win.modes.isEnabled())
        self.press("esc")
        self.assertEqual(self.win.hotkey, "f6")
        self.win.hotkey_btn.click()
        self.press("f8")
        self.assertEqual(self.win.hotkey, "f6")
        self.win.hotkey_btn.click()
        self.press("f7")
        self.assertEqual(self.win.hotkey, "f7")
        self.win.modes.select(2)
        self.win.key_btn.click()
        self.press("f7")
        self.assertEqual(self.win.key, "a")
        self.win.key_btn.click()
        self.press("b")
        self.assertEqual(self.win.plan().key, "b")
        self.runner.start.assert_not_called()
        self.press("f7")
        self.runner.start.assert_called_once_with(self.win.plan())

    def test_positions_can_be_added_reordered_duplicated_and_removed(self):
        self.controls.position.return_value = (-200, 50)
        self.win.where.select(1)
        self.press("f8")
        self.assertEqual(self.win.plan().position, (-200, 50))
        self.win.modes.select(1)
        self.win._begin("step")
        self.press("f6", "esc")
        self.runner.start.assert_not_called()
        self.assertTrue(self.win.content.isEnabled())
        self.press("f8")
        self.controls.position.return_value = (100, 200)
        self.press("f8")
        self.win.path.move(-1)
        self.win.path.duplicate()
        self.win.path.remove()
        self.assertEqual(self.win.plan().positions, ((100, 200, 100), (-200, 50, 100)))

    def test_draft_cannot_be_lost_or_saved_into_unrelated_profile(self):
        self.win.modes.select(3)
        self.win.text.entry.setText("example")
        with self.assertRaises(ValueError):
            self.win.plan()
        self.win.text.add_text()
        self.win.text.append((None, 0))
        self.assertEqual(self.win.plan().texts, (("example", 100), (None, 0)))
        self.win.modes.select(0)
        self.assertEqual(self.win.plan().texts, ())

    def test_profile_menu_load_and_delete(self):
        plan = Plan(mode="key", key="space", repeats=10)
        self.profiles.save("Saved", plan)
        self.win._profiles_menu()
        menu = self.win.profile_menu
        next(a for a in menu.actions() if a.text() == "Saved").trigger()
        self.assertEqual(self.win.key, " ")
        self.assertEqual(self.win.profile_name, "Saved")
        with patch.object(self.win, "_confirm", return_value=True):
            menu.actions()[-1].menu().actions()[0].trigger()
        self.assertEqual(self.profiles.names(), [])

    def test_countdown_stop_and_completion_feedback(self):
        self.runner.snapshot.return_value = Snapshot(state="countdown", remaining=2.4)
        self.press("f6")
        self.assertEqual(self.win.status.text(), "Starting in 3s")
        self.assertFalse(self.win.content.isEnabled())
        self.press("esc")
        self.runner.stop.assert_called_once()
        self.runner.snapshot.return_value = Snapshot("complete", 12, 6, 60)
        self.win.tick()
        self.assertEqual(self.win.actions.text(), "12")
        self.assertEqual(self.win.cycles.text(), "6")
        self.assertEqual(self.win.time.text(), "01:00")
        self.assertTrue(self.win.content.isEnabled())

    def test_disconnected_listener_blocks_playback_until_retry(self):
        self.controls.health_error.return_value = "Missing Accessibility permission"
        self.press("f6")
        self.runner.start.assert_not_called()
        self.runner.stop.assert_called_once()
        self.assertFalse(self.win.run.isEnabled())
        self.assertIn("Accessibility", self.win.notice.text())
        self.controls.health_error.return_value = ""
        self.win.retry.click()
        self.assertTrue(self.win.run.isEnabled())

    def test_close_during_countdown_stops_worker(self):
        mouse = Mock()
        self.win.runner = Runner(mouse, Mock())
        self.win.run.click()
        self.assertTrue(self.win.running)
        self.win.close()
        mouse.click.assert_not_called()
        self.assertEqual(self.win.runner.snapshot().state, "stopped")
        self.controls.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
