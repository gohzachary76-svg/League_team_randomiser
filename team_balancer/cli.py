"""Command-line interface.

    python -m team_balancer                    type players in one by one
    python -m team_balancer -f lobby.txt       read players from a file
    python -m team_balancer --presets          balance the ten preset players
    python -m team_balancer --ladder           show how ranks map to scores
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from .balancer import Player, greedy_pairing_seed, team_swap, total
from .ladder import APEX_COUNTS, DIVISION_TABLE, TOTAL_PLAYERS, ApexCutoffs, apex_ranges
from .players import PlayerSpec, parse_line
from .presets import CONFIDENCE, PRESETS
from .store import PlayerBook


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="team_balancer",
        description="Split a League of Legends lobby into two teams of equal size and similar total skill.",
    )
    source = p.add_mutually_exclusive_group()
    source.add_argument("-f", "--file", type=Path, help='read players from a file, one "name, rank" per line')
    source.add_argument("--presets", action="store_true", help="balance the ten preset players")
    source.add_argument("--ladder", action="store_true", help="print the rank-to-score table and exit")
    p.add_argument("-e", "--epsilon", type=float, default=50, help="swap tolerance: keep a swap if totals end within this (default 50)")
    p.add_argument("-n", "--iterations", type=int, default=500, help="number of random swaps to try (default 500)")
    p.add_argument("--seed", type=int, help="random seed, for repeatable results")
    p.add_argument("--gm-cutoff", type=int, default=972, help="lowest LP in Grandmaster on your server (default 972)")
    p.add_argument("--ch-cutoff", type=int, default=1567, help="lowest LP in Challenger on your server (default 1567)")
    p.add_argument("--players-file", type=Path, default=Path("saved_players.json"),
                   help="where entered players are remembered (default saved_players.json)")
    p.add_argument("--no-save", action="store_true", help="don't remember the players entered this time")
    return p


# ---------- Input ----------

def read_lobby_file(path: Path, book: PlayerBook) -> list[PlayerSpec]:
    specs, errors = [], []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as e:
        raise SystemExit(f"error: couldn't read {path}: {e.strerror}")
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            specs.append(parse_line(line, book.get))
        except ValueError as e:
            errors.append(f"  line {number}: {e}")
    if errors:
        raise SystemExit(f"error: {path} has problems:\n" + "\n".join(errors))
    return specs


def interactive_entry(book: PlayerBook, cutoffs: ApexCutoffs) -> list[PlayerSpec]:
    print('Enter one player per line as "name, rank", for example "Faker#KR1, Diamond II 45".')
    print('Ranks: Iron to Diamond need a division (IV-I); LP is optional. Or use "name, custom 52.5".')
    print("Type a saved name on its own to reuse it, \"undo\" to remove the last player,")
    print("and press Enter on an empty line when you're done.")
    names = book.names()
    if names:
        print("Saved players: " + ", ".join(names))
    print()

    specs: list[PlayerSpec] = []
    while True:
        try:
            line = input(f"  Player {len(specs) + 1}: ").strip()
        except EOFError:          # input ended (Ctrl-D, or a piped file ran out)
            print()
            return specs          # check_lobby reports a lobby that is too small or odd
        if line.lower() == "undo":
            if specs:
                print(f"    removed {specs.pop().name}")
            continue
        if not line:
            if len(specs) < 2:
                print("    Add at least two players.")
                continue
            if len(specs) % 2:
                print(f"    Teams need an even number of players. You have {len(specs)}, so add one or type \"undo\".")
                continue
            return specs
        try:
            spec = parse_line(line, book.get)
        except ValueError as e:
            print(f"    {e}")
            continue
        if any(s.name.lower() == spec.name.lower() for s in specs):
            print(f"    {spec.name} is already in the lobby.")
            continue
        specs.append(spec)
        print(f"    {spec.label()}: score {spec.score(cutoffs):.1f}")


def check_lobby(specs: list[PlayerSpec]) -> None:
    if len(specs) < 2:
        raise SystemExit("error: add at least two players")
    if len(specs) % 2:
        raise SystemExit(f"error: teams need an even number of players; there are {len(specs)}")
    seen = set()
    for s in specs:
        if s.name.lower() in seen:
            raise SystemExit(f"error: {s.name} appears twice")
        seen.add(s.name.lower())


# ---------- Output ----------

def print_ladder(cutoffs: ApexCutoffs) -> None:
    print(f"{'Rank':<14}{'At or below top':>16}{'z at top':>10}{'Score range':>15}")
    for d in DIVISION_TABLE:
        if d.division == "IV":
            print()
        rank = f"{d.tier} {d.division}"
        print(f"{rank:<14}{d.cum_top * 100:>15.2f}%{d.z_top:>10.3f}{d.score_bottom:>8.1f} - {d.score_top:<5.1f}")
    print()
    cum = DIVISION_TABLE[-1].cum_top
    for (tier, count), (_, (lo, hi, s_lo, s_hi)) in zip(APEX_COUNTS, apex_ranges(cutoffs).items()):
        cum += count / TOTAL_PLAYERS
        lp = f"{lo}+ LP" if tier == "Challenger" else f"{lo}-{hi} LP"
        print(f"{tier:<14}{min(cum, 1) * 100:>15.2f}%{lp:>14}{s_lo:>4} - {s_hi}")
    print("\nSource: lolvalue.com/lol-rank-distribution, 2 October 2026.")


def print_presets() -> None:
    print("Preset players (scored from op.gg profiles, 4 October 2026):")
    for spec in sorted(PRESETS, key=lambda s: -s.custom):
        print(f"  {spec.name:<10}{spec.custom:>6.1f}   confidence: {CONFIDENCE[spec.name]}")
    print()


def print_teams(team_a: list[Player], team_b: list[Player], seed_diff: float) -> None:
    a, b = total(team_a), total(team_b)
    share = 100 * a / (a + b) if a + b else 50
    width = max(len(p.name) for p in team_a + team_b) + 2
    for side, team in (("Blue side", team_a), ("Red side", team_b)):
        print(f"\n{side}: total {total(team):.1f}")
        for p in sorted(team, key=lambda p: -p.skill):
            print(f"  {p.skill:>5.1f}  {p.name:<{width}}{p.label}")
    print(f"\nDifference: {abs(a - b):.1f} (greedy seed: {seed_diff:.1f}). Blue side holds {share:.1f}% of total skill.")
    print("Swaps are random, so running again can give a different split.")


# ---------- Main ----------

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        cutoffs = ApexCutoffs(args.gm_cutoff, args.ch_cutoff)
    except ValueError as e:
        parser.error(str(e))
    if args.epsilon < 0:
        parser.error("--epsilon must be 0 or more")
    if not 0 <= args.iterations <= 1_000_000:
        parser.error("--iterations must be between 0 and 1,000,000")

    if args.ladder:
        print_ladder(cutoffs)
        return 0

    book = PlayerBook(args.players_file)
    if args.presets:
        print_presets()
        specs = list(PRESETS)
    elif args.file:
        specs = read_lobby_file(args.file, book)
    else:
        try:
            specs = interactive_entry(book, cutoffs)
        except KeyboardInterrupt:
            print()
            return 130
    check_lobby(specs)

    players = [Player(s.name, s.score(cutoffs), s.label()) for s in specs]
    rng = random.Random(args.seed)
    seed_a, seed_b = greedy_pairing_seed(players)
    team_a, team_b = team_swap(seed_a, seed_b, args.epsilon, args.iterations, rng)
    print_teams(team_a, team_b, abs(total(seed_a) - total(seed_b)))

    if not args.no_save and not args.presets:
        book.remember(specs)
        try:
            book.save()
        except OSError as e:
            print(f"warning: couldn't save players to {book.path}: {e.strerror}", file=sys.stderr)
    return 0
