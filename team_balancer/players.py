"""Player entries and the text format used to type them in.

A line is "name, rank" or "name, custom score":

    Faker#KR1, Diamond II 45
    Player B, gold2 30lp
    Player C, Master 350
    Player D, custom 52.5

A name on its own looks the player up among the presets and saved players.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .ladder import APEX_TIERS, DEFAULT_CUTOFFS, TIERS, ApexCutoffs, Rank, score_rank

_TIER_ALIASES = {t.lower(): t for t in TIERS} | {
    "plat": "Platinum", "emer": "Emerald", "em": "Emerald", "dia": "Diamond", "diamon": "Diamond",
    "gm": "Grandmaster", "chall": "Challenger", "chal": "Challenger", "chally": "Challenger",
}
_DIVISION_ALIASES = {"iv": "IV", "4": "IV", "iii": "III", "3": "III", "ii": "II", "2": "II", "i": "I", "1": "I"}


@dataclass(frozen=True)
class PlayerSpec:
    """A player as entered: a name plus either a rank or a custom score (1-100)."""
    name: str
    rank: Rank | None = None
    custom: float | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("a player needs a name")
        if (self.rank is None) == (self.custom is None):
            raise ValueError("give either a rank or a custom score, not both")
        if self.custom is not None and not 1 <= self.custom <= 100:
            raise ValueError("custom scores must be between 1 and 100")

    def score(self, cutoffs: ApexCutoffs = DEFAULT_CUTOFFS) -> float:
        return self.custom if self.rank is None else score_rank(self.rank, cutoffs)

    def label(self) -> str:
        return f"custom score {self.custom:.1f}" if self.rank is None else self.rank.label()

    def to_dict(self) -> dict:
        if self.rank is None:
            return {"name": self.name, "custom": self.custom}
        return {"name": self.name, "tier": self.rank.tier, "division": self.rank.division, "lp": self.rank.lp}

    @classmethod
    def from_dict(cls, d: dict) -> PlayerSpec:
        if d.get("custom") is not None:
            return cls(str(d["name"]), custom=float(d["custom"]))
        return cls(str(d["name"]), rank=Rank(d["tier"], d.get("division"), d.get("lp")))


def _parse_number(token: str, what: str) -> float:
    try:
        return float(token)
    except ValueError:
        raise ValueError(f"{token!r} isn't a number ({what})") from None


def parse_rating(text: str) -> Rank | float:
    """Parse the part after the comma: a rank such as 'Gold II 45' or a custom score."""
    s = text.strip().lower()
    s = re.sub(r"(?<=[a-z])(?=\d)", " ", s)             # gold2 -> gold 2
    s = re.sub(r"(?<=\d)\s*lp\b", "", s)                 # 45lp, 45 lp -> 45
    tokens = s.split()
    if not tokens:
        raise ValueError("missing a rank or score")

    if tokens[0] in ("custom", "score"):
        if len(tokens) != 2:
            raise ValueError("write a custom score as 'custom 52.5'")
        return _parse_number(tokens[1], "custom score")
    if len(tokens) == 1 and tokens[0] not in _TIER_ALIASES:
        return _parse_number(tokens[0], "custom score")

    tier = _TIER_ALIASES.get(tokens[0])
    if tier is None:
        raise ValueError(f"{tokens[0]!r} isn't a rank. Use Iron to Challenger, or 'custom <score>'")
    rest = tokens[1:]

    if tier in APEX_TIERS:
        if len(rest) > 1:
            raise ValueError(f"{tier} has no divisions: write e.g. '{tier} 350'")
        lp = None
        if rest:
            if rest[0] in _DIVISION_ALIASES and not rest[0].isdigit():
                raise ValueError(f"{tier} has no divisions: write e.g. '{tier} 350'")
            lp = int(_parse_number(rest[0], "LP"))
        return Rank(tier, None, lp)

    if not rest or rest[0] not in _DIVISION_ALIASES:
        raise ValueError(f"{tier} needs a division (IV, III, II, I or 4-1), e.g. '{tier} II 45'")
    if len(rest) > 2:
        raise ValueError(f"too many values after '{tier} {_DIVISION_ALIASES[rest[0]]}'")
    lp = int(_parse_number(rest[1], "LP")) if len(rest) == 2 else None
    return Rank(tier, _DIVISION_ALIASES[rest[0]], lp)


def parse_line(line: str, lookup=None) -> PlayerSpec:
    """Parse 'name, rank'. A bare name is resolved with lookup(name) -> PlayerSpec | None."""
    if "," in line:
        name, rating_text = (part.strip() for part in line.split(",", 1))
        if not name:
            raise ValueError("missing a name before the comma")
        rating = parse_rating(rating_text)
        if isinstance(rating, Rank):
            return PlayerSpec(name, rank=rating)
        return PlayerSpec(name, custom=rating)

    name = line.strip()
    found = lookup(name) if lookup else None
    if found is None:
        raise ValueError(f"{name!r} isn't a saved player. Add a rank after a comma, e.g. '{name}, Gold II 45'")
    return found
