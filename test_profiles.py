"""Profile storage tests always use a temporary user directory."""

import json
import unittest
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from engine import Plan
from profiles import Profiles, decode


class ProfileTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "Auto Clicker" / "profiles.json"
        self.store = Profiles(self.path)

    def test_no_implicit_writes(self):
        self.assertEqual(self.store.names(), [])
        self.store.delete("Missing")
        with self.assertRaisesRegex(ValueError, "no longer exists"):
            self.store.load("Missing")
        self.assertFalse(self.path.parent.exists())

    def test_all_modes_round_trip_through_a_fresh_store(self):
        plans = {
            "Click": Plan(position=(-120, 0), button="middle", clicks=2, delay_s=0),
            "Route": Plan(
                mode="sequence", button="right", positions=((0, 9, 0), (-9, 3, 888)),
                rates=(1.25, 8), repeats=4, hotkey="f10",
            ),
            "key": Plan(mode="key", key="enter", interval_ms=75),
            "輸入": Plan(mode="text", texts=(("你好\n☀", 400), (None, 0), ("  ", 25))),
        }
        for name, plan in plans.items():
            self.store.save(name, plan)
        reopened = Profiles(self.path)
        self.assertEqual(reopened.names(), ["Click", "key", "Route", "輸入"])
        for name, plan in plans.items():
            self.assertEqual(reopened.load(name), plan)

    def test_replace_one_profile_and_delete_another(self):
        self.store.save("  First  ", Plan())
        self.store.save("Second", Plan(mode="key"))
        self.store.save("First", Plan(repeats=2))
        self.assertEqual(self.store.names(), ["First", "Second"])
        self.assertEqual(self.store.load("Second"), Plan(mode="key"))
        self.store.delete("Second")
        self.assertEqual(self.store.names(), ["First"])
        self.assertEqual(self.store.load("First"), Plan(repeats=2))

    def test_invalid_saves_preserve_the_original(self):
        self.store.save("x" * 48, Plan(repeats=4))
        original = self.path.read_bytes()
        for name in (None, "", "   ", "a\nb", "bad\x00name", "x" * 49):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.store.save(name, Plan())
        with self.assertRaises(ValueError):
            self.store.save("x" * 48, Plan(interval_ms=1))
        self.assertEqual(self.path.read_bytes(), original)

    def test_malformed_record_does_not_fall_back_to_defaults(self):
        valid = asdict(Plan())
        missing_limit = valid.copy()
        del missing_limit["repeats"]
        for record in (
            None, [], {}, list(valid.items()), missing_limit,
            valid | {"extra": True}, valid | {"button": "invalid"},
            valid | {"repeats": False}, valid | {"rates": [10, 1]},
            valid | {"position": [1, "2"]}, valid | {"positions": ""},
            valid | {"texts": {}}, valid | {"texts": [None]},
            valid | {"hotkey": "esc"}, valid | {"mode": "sequence"},
        ):
            with self.subTest(record=record), self.assertRaisesRegex(ValueError, "Invalid profile"):
                decode(record)

    def test_one_invalid_profile_does_not_block_other_profiles(self):
        self.store.save("Good", Plan())
        data = json.loads(self.path.read_text(encoding="utf-8"))
        data["profiles"]["Bad"] = []
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Invalid profile"):
            self.store.load("Bad")
        self.assertEqual(self.store.load("Good"), Plan())
        self.store.delete("Bad")
        self.assertEqual(self.store.names(), ["Good"])

    def test_corrupt_or_unknown_files_are_never_overwritten(self):
        self.path.parent.mkdir()
        for raw in (
            b"{", b"[]", b"\xff", b"[" * 2000,
            b'{"version":1,"profiles":[]}',
            b'{"version":true,"profiles":{}}',
            b'{"version":1.0,"profiles":{}}',
            b'{"version":2,"profiles":{}}',
            b'{"version":1,"profiles":{"A": {}, "A": {}}}',
        ):
            with self.subTest(file=raw[:48]):
                self.path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    self.store.save("A", Plan())
                with self.assertRaises(ValueError):
                    self.store.delete("A")
                self.assertEqual(self.path.read_bytes(), raw)

    def test_failed_write_or_replacement_leaves_only_the_original(self):
        self.store.save("A", Plan(repeats=9))
        original = self.path.read_bytes()

        def fail_replace(source, destination):
            # The old file still exists when the full new file is ready.
            self.assertEqual(Path(source).parent, self.path.parent)
            self.assertEqual(Path(destination).read_bytes(), original)
            self.assertEqual(Profiles(Path(source)).load("A"), Plan(repeats=1))
            raise PermissionError("File is locked")

        with patch("profiles.os.replace", side_effect=fail_replace), self.assertRaises(PermissionError):
            self.store.save("A", Plan(repeats=1))
        with patch("profiles.os.fsync", side_effect=OSError("Disk full")), self.assertRaises(OSError):
            self.store.delete("A")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
