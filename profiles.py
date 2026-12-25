"""Versioned, local profiles. Only explicit saves write user input to disk."""

import json
import os
from dataclasses import asdict, fields
from pathlib import Path
from tempfile import NamedTemporaryFile

from engine import Plan


def _unique_fields(pairs: list[tuple[str, object]]) -> dict:
    # JSON normally keeps the last duplicate silently, losing a profile on save.
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate profile name or setting.")
    return values


def _array(value: object, name: str) -> tuple:
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"Expected a list for {name}.")
    return tuple(value)


def decode(data: dict) -> Plan:
    try:
        # Missing fields like "repeats" must never silently become unlimited.
        if not isinstance(data, dict) or data.keys() != {field.name for field in fields(Plan)}:
            raise ValueError("Expected a complete set of automation settings.")
        settings = data.copy()
        for name in ("rates", "position"):
            if settings[name] is not None:
                settings[name] = _array(settings[name], name)
        for name in ("positions", "texts"):
            steps = _array(settings[name], name)
            settings[name] = tuple(_array(step, name) for step in steps)
        plan = Plan(**settings)
        plan.validate()
        return plan
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Invalid profile. {exc}") from exc


class Profiles:
    def __init__(self, path: Path):
        self.path = path

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
        except FileNotFoundError:
            return {}
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"Cannot read {self.path}. The original file is unchanged.") from exc
        if (
            not isinstance(data, dict)
            or type(data.get("version")) is not int
            or data["version"] != 1
            or not isinstance(data.get("profiles"), dict)
        ):
            raise ValueError(f"Unsupported profiles file. Check {self.path}.")
        return data["profiles"]

    def _write(self, profiles: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = NamedTemporaryFile(mode="w", dir=self.path.parent, encoding="utf-8", delete=False)
        try:
            with temp:
                json.dump(
                    {"version": 1, "profiles": profiles}, temp,
                    ensure_ascii=False, allow_nan=False, indent=2,
                )
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(temp.name, self.path)
        finally:
            Path(temp.name).unlink(missing_ok=True)

    def names(self) -> list[str]:
        return sorted(self._read(), key=str.casefold)

    def load(self, name: str) -> Plan:
        profiles = self._read()
        if name not in profiles:
            raise ValueError("This profile no longer exists.")
        return decode(profiles[name])

    def save(self, name: str, plan: Plan) -> None:
        name = name.strip() if isinstance(name, str) else ""
        if not name or len(name) > 48 or not name.isprintable():
            raise ValueError("Choose a profile name between 1 and 48 characters.")
        plan.validate()
        profiles = self._read()
        profiles[name] = asdict(plan)
        self._write(profiles)

    def delete(self, name: str) -> None:
        profiles = self._read()
        if name in profiles:
            del profiles[name]
            self._write(profiles)
