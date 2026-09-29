import unittest
from pynput import keyboard

from app import (
    key_from_name,
    is_interval_input,
    normalize_key,
    run_sequence_cycle,
    validate_gap,
    validate_interval,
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


if __name__ == "__main__":
    unittest.main()