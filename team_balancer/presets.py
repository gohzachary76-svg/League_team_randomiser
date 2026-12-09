"""Preset players, scored from public op.gg profiles (SEA) on 4 October 2026.

The scores come from scripts/score_players.py, a separate model from the rank
model in ladder.py. Account names are anonymised.
"""
from .players import PlayerSpec

# (name, score, confidence)
_PRESET_DATA = (
    ("Player A", 49.5, "high"),
    ("Player B", 42.7, "medium"),
    ("Player C", 43.9, "low"),
    ("Player D", 48.4, "medium"),
    ("Player E", 69.3, "high"),
    ("Player F", 74.2, "medium"),
    ("Player G", 36.3, "medium"),
    ("Player H", 32.0, "medium"),
    ("Player I", 11.0, "very low"),   # no ranked data at all: a new-account guess
    ("Player J", 40.5, "low"),
)

PRESETS: tuple[PlayerSpec, ...] = tuple(PlayerSpec(name, custom=score) for name, score, _ in _PRESET_DATA)
CONFIDENCE: dict[str, str] = {name: conf for name, _, conf in _PRESET_DATA}
