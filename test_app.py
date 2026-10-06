import unittest
from pynput import keyboard

from app import (
    action_interval_seconds,
    key_from_name,
    is_interval_input,
    is_repeat_input,
    is_rate_input,
    has_reached_repeat_limit,
    normalize_key,
    random_rate_interval_seconds,
    run_keyboard_sequence_cycle,
    run_sequence_cycle,
    send_keyboard_input,
    validate_gap,
    validate_interval,
    validate_repeat_times,
    validate_rate,
    validate_rate_range,
)


class NormalizeKeyTests(unittest.TestCase):
    def test_normalizes_letters_and_function_keys(self) -> None:
        self.assertEqual(normalize_key("A"), "a")
        self.assertEqual(normalize_key("F6"), "f6")

    def test_maps_tk_aliases_to_pynput_names(self) -> None:
        self.assertEqual(normalize_key("Control_L"), "ctrl_l")
        self.assertEqual(normalize_key("Return"), "enter")

    def test_tk_punctuation_keysyms_match_pynput_characters(self) -> None:
        self.assertEqual(normalize_key("comma"), ",")
        self.assertEqual(
            normalize_key("comma"),
            normalize_key(keyboard.KeyCode.from_char(",").char),
        )
        self.assertEqual(normalize_key("exclam"), "!")


class KeyboardTargetTests(unittest.TestCase):
    def test_converts_character_and_function_keys(self) -> None:
        self.assertEqual(key_from_name("a").char, "a")
        self.assertEqual(key_from_name("F6").name, "f6")

    def test_rejects_unsupported_keys(self) -> None:
        with self.assertRaises(ValueError):
            key_from_name("not-a-key")

    def test_types_text_targets_and_taps_key_targets(self) -> None:
        class Controller:
            def __init__(self) -> None:
                self.events = []

            def type(self, text: str) -> None:
                self.events.append(("type", text))

            def press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
                self.events.append(("press", key))

            def release(self, key: keyboard.Key | keyboard.KeyCode) -> None:
                self.events.append(("release", key))

        controller = Controller()
        send_keyboard_input("Hello, world!", controller)
        enter_key = key_from_name("enter")
        send_keyboard_input(enter_key, controller)

        self.assertEqual(
            controller.events,
            [
                ("type", "Hello, world!"),
                ("press", enter_key),
                ("release", enter_key),
            ],
        )


class ValidateIntervalTests(unittest.TestCase):
    def test_interval_entry_accepts_only_ascii_digits_or_empty(self) -> None:
        for value in ("", "0", "120", "3600000"):
            with self.subTest(value=value):
                self.assertTrue(is_interval_input(value))
        for value in ("1.5", "-1", "1a", ",", "１２"):
            with self.subTest(value=value):
                self.assertFalse(is_interval_input(value))

    def test_accepts_boundary_intervals(self) -> None:
        self.assertEqual(validate_interval("10"), 10)
        self.assertEqual(validate_interval("3600000"), 3_600_000)

    def test_rejects_non_integer_and_out_of_range_values(self) -> None:
        for value in ("fast", "9", "3600001"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_interval(value)


class RepeatTimesTests(unittest.TestCase):
    def test_repeat_input_accepts_only_ascii_digits_or_empty(self) -> None:
        for value in ("", "0", "1", "100"):
            with self.subTest(value=value):
                self.assertTrue(is_repeat_input(value))
        for value in ("-1", "1.5", "1a", "１２"):
            with self.subTest(value=value):
                self.assertFalse(is_repeat_input(value))

    def test_validates_repeat_count_and_unlimited_mode(self) -> None:
        self.assertEqual(validate_repeat_times("0"), 0)
        self.assertEqual(validate_repeat_times("12"), 12)
        for value in ("", "-1", "1.5", "many"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_repeat_times(value)

    def test_detects_repeat_limit(self) -> None:
        self.assertFalse(has_reached_repeat_limit(0, 0))
        self.assertFalse(has_reached_repeat_limit(2, 3))
        self.assertTrue(has_reached_repeat_limit(3, 3))


class RandomRateTests(unittest.TestCase):
    def test_rate_input_accepts_decimal_values(self) -> None:
        for value in ("", "0", "5", "1.25", ".5", "5."):
            with self.subTest(value=value):
                self.assertTrue(is_rate_input(value))
        for value in ("1.2.3", "-1", "1a", "１"):
            with self.subTest(value=value):
                self.assertFalse(is_rate_input(value))

    def test_validates_rate_limits_and_order(self) -> None:
        self.assertEqual(validate_rate("5.5"), 5.5)
        self.assertEqual(validate_rate_range("2", "10"), (2.0, 10.0))
        for value in ("0", "0.009", "100.1", "NaN", "inf"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_rate(value)
        with self.assertRaises(ValueError):
            validate_rate_range("10", "2")

    def test_random_rate_converts_sampled_clicks_per_second_to_delay(self) -> None:
        delay = random_rate_interval_seconds(
            (2.0, 10.0),
            lambda low, high: min(low, high),
        )
        self.assertEqual(delay, 0.5)

    def test_random_rate_replaces_fixed_or_step_delay(self) -> None:
        choose_low_rate = lambda low, high: min(low, high)
        self.assertEqual(action_interval_seconds(0.25, None), 0.25)
        self.assertEqual(
            action_interval_seconds(0.25, (2.0, 10.0), choose_low_rate),
            0.5,
        )


class ClickSequenceTests(unittest.TestCase):
    def test_runs_positions_in_order_with_each_step_gap(self) -> None:
        steps = ((120, 240, 100), (800, 450, 275))
        clicked = []
        waits = []

        completed = run_sequence_cycle(
            steps,
            lambda x, y: clicked.append((x, y)),
            lambda delay: waits.append(delay) or False,
        )

        self.assertTrue(completed)
        self.assertEqual(clicked, [(120, 240), (800, 450)])
        self.assertEqual(waits, [0.1, 0.275])

    def test_can_skip_last_gap_when_repeat_limit_is_reached(self) -> None:
        steps = ((120, 240, 100), (800, 450, 275))
        clicked = []
        waits = []

        completed = run_sequence_cycle(
            steps,
            lambda x, y: clicked.append((x, y)),
            lambda delay: waits.append(delay) or False,
            wait_after_last=False,
        )

        self.assertTrue(completed)
        self.assertEqual(clicked, [(120, 240), (800, 450)])
        self.assertEqual(waits, [0.1])

    def test_stops_after_the_wait_requests_stop(self) -> None:
        steps = ((120, 240, 100), (800, 450, 275))
        clicked = []

        completed = run_sequence_cycle(
            steps,
            lambda x, y: clicked.append((x, y)),
            lambda _delay: True,
        )

        self.assertFalse(completed)
        self.assertEqual(clicked, [(120, 240)])

    def test_validates_step_gaps(self) -> None:
        self.assertEqual(validate_gap("0"), 0)
        self.assertEqual(validate_gap("3600000"), 3_600_000)
        for value in ("wait", "-1", "3600001"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_gap(value)


class KeyboardSequenceTests(unittest.TestCase):
    def test_runs_text_and_enter_steps_in_order_with_each_step_gap(self) -> None:
        steps = (("Hello", 100), (keyboard.Key.enter, 250), ("world", 0))
        sent = []
        waits = []

        completed = run_keyboard_sequence_cycle(
            steps,
            sent.append,
            lambda delay: waits.append(delay) or False,
        )

        self.assertTrue(completed)
        self.assertEqual(sent, ["Hello", keyboard.Key.enter, "world"])
        self.assertEqual(waits, [0.1, 0.25, 0])

    def test_stops_after_the_wait_requests_stop(self) -> None:
        steps = (("Hello", 100), (keyboard.Key.enter, 250))
        sent = []
        waits = []

        completed = run_keyboard_sequence_cycle(
            steps,
            sent.append,
            lambda delay: waits.append(delay) is None,
        )

        self.assertFalse(completed)
        self.assertEqual(sent, ["Hello"])
        self.assertEqual(waits, [0.1])

    def test_can_skip_last_gap_when_repeat_limit_is_reached(self) -> None:
        steps = (("Hello", 100), (keyboard.Key.enter, 250))
        sent = []
        waits = []

        completed = run_keyboard_sequence_cycle(
            steps,
            sent.append,
            lambda delay: waits.append(delay) or False,
            wait_after_last=False,
        )

        self.assertTrue(completed)
        self.assertEqual(sent, ["Hello", keyboard.Key.enter])
        self.assertEqual(waits, [0.1])


if __name__ == "__main__":
    unittest.main()