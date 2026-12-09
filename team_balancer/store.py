"""Presets plus players saved from earlier runs, so a name can be reused on its own."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .players import PlayerSpec
from .presets import PRESETS


class PlayerBook:
    def __init__(self, path: Path | None = None):
        self.path = path
        self._presets = {p.name.lower(): p for p in PRESETS}
        self._saved: dict[str, PlayerSpec] = self._load()

    def _load(self) -> dict[str, PlayerSpec]:
        if self.path is None or not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return {key: PlayerSpec.from_dict(value) for key, value in raw.items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"warning: ignoring {self.path} because it couldn't be read ({e})", file=sys.stderr)
            return {}

    def get(self, name: str) -> PlayerSpec | None:
        key = name.strip().lower()
        return self._saved.get(key) or self._presets.get(key)

    def names(self) -> list[str]:
        merged = {**{k: p.name for k, p in self._presets.items()}, **{k: p.name for k, p in self._saved.items()}}
        return sorted(merged.values(), key=str.lower)

    def remember(self, specs) -> None:
        """Save players whose entry differs from the preset with the same name."""
        for spec in specs:
            key = spec.name.lower()
            if self._presets.get(key) != spec:
                self._saved[key] = spec

    def save(self) -> None:
        if self.path is None:
            return
        data = {key: spec.to_dict() for key, spec in sorted(self._saved.items())}
        self.path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
