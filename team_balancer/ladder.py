"""Rank -> skill score model.

Every division from Iron IV to Diamond I is placed by the share of ranked
players at or below its top. That share is converted to a z-score with the
inverse normal CDF, and the z-scores are mapped linearly onto 0-60. Master,
Grandmaster and Challenger have no divisions, so their LP is mapped onto
60-70, 70-80 and 80-95 using the LP cutoffs of the server.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import NormalDist

# Ranked Solo/Duo players per division, all regions, bottom to top.
# Source: https://lolvalue.com/lol-rank-distribution, counted 2 October 2026.
LADDER_COUNTS: tuple[tuple[str, str, int], ...] = (
    ("Iron", "IV", 72917), ("Iron", "III", 77483), ("Iron", "II", 160214), ("Iron", "I", 285989),
    ("Bronze", "IV", 742329), ("Bronze", "III", 615046), ("Bronze", "II", 650413), ("Bronze", "I", 574795),
    ("Silver", "IV", 980206), ("Silver", "III", 861554), ("Silver", "II", 868597), ("Silver", "I", 701925),
    ("Gold", "IV", 1362395), ("Gold", "III", 979023), ("Gold", "II", 878726), ("Gold", "I", 619737),
    ("Platinum", "IV", 1213729), ("Platinum", "III", 755529), ("Platinum", "II", 625562), ("Platinum", "I", 430040),
    ("Emerald", "IV", 868344), ("Emerald", "III", 461233), ("Emerald", "II", 336198), ("Emerald", "I", 525021),
    ("Diamond", "IV", 239035), ("Diamond", "III", 99821), ("Diamond", "II", 202644), ("Diamond", "I", 100423),
)
APEX_COUNTS: tuple[tuple[str, int], ...] = (("Master", 110974), ("Grandmaster", 6901), ("Challenger", 2900))
TOTAL_PLAYERS = sum(n for *_, n in LADDER_COUNTS) + sum(n for _, n in APEX_COUNTS)

TIERS = ("Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond",
         "Master", "Grandmaster", "Challenger")
APEX_TIERS = ("Master", "Grandmaster", "Challenger")
DIVISIONS = ("IV", "III", "II", "I")


def rescale(x: float, old_min: float, old_max: float, new_min: float, new_max: float) -> float:
    return new_min + ((x - old_min) / (old_max - old_min)) * (new_max - new_min)


@dataclass(frozen=True)
class Division:
    tier: str
    division: str
    cum_top: float      # share of ranked players at or below the top of this division
    z_top: float        # that share as a z-score
    score_bottom: float
    score_top: float


def _build_division_table() -> tuple[Division, ...]:
    normal = NormalDist()
    running = 0
    tops: list[tuple[str, str, float, float]] = []
    for tier, div, count in LADDER_COUNTS:
        running += count
        cum = running / TOTAL_PLAYERS
        tops.append((tier, div, cum, normal.inv_cdf(cum)))

    # The bottom of Iron IV has a cumulative share of 0, so z = -infinity.
    # Extrapolate it instead, assuming Iron IV spans the same z-width as Iron III.
    z_floor = tops[0][3] - (tops[1][3] - tops[0][3])
    z_master_entry = tops[-1][3]

    table = []
    previous_top = 0.0
    for tier, div, cum, z in tops:
        score_top = rescale(z, z_floor, z_master_entry, 0, 60)
        table.append(Division(tier, div, cum, z, previous_top, score_top))
        previous_top = score_top
    return tuple(table)


DIVISION_TABLE = _build_division_table()
_BY_KEY = {(d.tier, d.division): d for d in DIVISION_TABLE}


@dataclass(frozen=True)
class ApexCutoffs:
    """Lowest LP in Grandmaster and in Challenger. These vary by server and rise through a split."""
    grandmaster: int = 972
    challenger: int = 1567

    def __post_init__(self) -> None:
        if self.grandmaster <= 0 or self.challenger <= self.grandmaster:
            raise ValueError("the Challenger cutoff must be above the Grandmaster cutoff, and both above 0")


DEFAULT_CUTOFFS = ApexCutoffs()


def apex_ranges(cutoffs: ApexCutoffs) -> dict[str, tuple[int, int, int, int]]:
    """(lowest LP, highest LP, lowest score, highest score) for each apex tier."""
    gm, ch = cutoffs.grandmaster, cutoffs.challenger
    return {
        "Master": (0, gm, 60, 70),
        "Grandmaster": (gm, ch, 70, 80),
        "Challenger": (ch, ch + (ch - gm), 80, 95),
    }


@dataclass(frozen=True)
class Rank:
    tier: str
    division: str | None = None
    lp: int | None = None       # None means "unknown": counts as halfway through the division

    def __post_init__(self) -> None:
        if self.tier not in TIERS:
            raise ValueError(f"unknown tier {self.tier!r}")
        if self.tier in APEX_TIERS:
            if self.division is not None:
                raise ValueError(f"{self.tier} has no divisions")
        elif self.division not in DIVISIONS:
            raise ValueError(f"{self.tier} needs a division: IV, III, II or I")
        if self.lp is not None:
            if self.lp < 0:
                raise ValueError("LP can't be negative")
            if self.tier not in APEX_TIERS and self.lp > 99:
                raise ValueError("LP within a division must be 0-99")

    def label(self) -> str:
        base = self.tier if self.division is None else f"{self.tier} {self.division}"
        return base if self.lp is None else f"{base}, {self.lp} LP"


def score_rank(rank: Rank, cutoffs: ApexCutoffs = DEFAULT_CUTOFFS) -> float:
    if rank.tier in APEX_TIERS:
        lo, hi, s_lo, s_hi = apex_ranges(cutoffs)[rank.tier]
        x = (lo + hi) / 2 if rank.lp is None else min(max(rank.lp, lo), hi)
        return rescale(x, lo, hi, s_lo, s_hi)
    d = _BY_KEY[(rank.tier, rank.division)]
    position = 0.5 if rank.lp is None else rank.lp / 100
    return d.score_bottom + position * (d.score_top - d.score_bottom)
