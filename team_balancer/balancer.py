"""Greedy pairing seed followed by a randomised swap walk."""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Player:
    name: str
    skill: float
    label: str = ""


def total(team: list[Player]) -> float:
    return sum(p.skill for p in team)


def greedy_pairing_seed(players: list[Player]) -> tuple[list[Player], list[Player]]:
    """Sort by skill, take players in pairs, and give the stronger of each pair
    to whichever team is currently behind."""
    if len(players) % 2 != 0:
        raise ValueError("greedy_pairing_seed requires an even number of players")

    ordered = sorted(players, key=lambda p: p.skill, reverse=True)
    team_a: list[Player] = []
    team_b: list[Player] = []

    for i in range(0, len(ordered), 2):
        if total(team_a) > total(team_b):
            team_a.append(ordered[i + 1])
            team_b.append(ordered[i])
        else:
            team_a.append(ordered[i])
            team_b.append(ordered[i + 1])

    return team_a, team_b


def team_swap(
    team_a: list[Player],
    team_b: list[Player],
    epsilon: float,
    iterations: int,
    rng: random.Random | None = None,
) -> tuple[list[Player], list[Player]]:
    """Try random cross-team swaps; keep a swap if the totals end up within epsilon.

    This deliberately does not optimise. Epsilon is a fairness bound, and the walk
    returns a random split within it, so the same lobby gives varied teams.
    Works on copies, so the seed passed in is left unchanged.
    """
    rng = rng or random.Random()
    team_a, team_b = list(team_a), list(team_b)
    for _ in range(iterations):
        a_index = rng.randint(0, len(team_a) - 1)
        b_index = rng.randint(0, len(team_b) - 1)
        a_swap = team_a[a_index]
        b_swap = team_b[b_index]
        a_new_score = total(team_a) - a_swap.skill + b_swap.skill
        b_new_score = total(team_b) + a_swap.skill - b_swap.skill
        if abs(a_new_score - b_new_score) <= epsilon:
            team_a[a_index] = b_swap
            team_b[b_index] = a_swap

    return team_a, team_b
