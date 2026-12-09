# Team balancer

A command-line tool that splits a League of Legends custom-game lobby into two teams of equal size and similar total skill. It's written in Python 3.10+ with only the standard library, so there's nothing to install.

```
$ python -m team_balancer -f examples/lobby.txt --seed 1

Blue side: total 207.7
   53.8  Braum#EUW         Diamond III, 40 LP
   50.7  Caitlyn#EUW       Emerald I, 75 LP
   ...
Red side: total 211.5
   62.2  Aatrox#EUW        Master, 210 LP
   ...
Difference: 3.8 (greedy seed: 3.0). Blue side holds 49.5% of total skill.
```

## Usage

```bash
python -m team_balancer                    # type players in one by one
python -m team_balancer -f lobby.txt       # read players from a file
python -m team_balancer --presets          # balance the ten preset players
python -m team_balancer --ladder           # show how every rank maps to a score
python -m team_balancer --help             # all options
```

Each player goes on one line as `name, rank` or `name, custom <1-100>`:

```
Faker#KR1, Diamond II 45
Someone#SEA, gold2 30lp
Another#SEA, Master 350
Friend#SEA, custom 52.5
Player A
```

Iron to Diamond need a division, written as IV to I or 4 to 1. LP is optional; if you leave it out, the player counts as halfway through the division. A name on its own reuses a preset, or a player saved from an earlier run (players are remembered in `saved_players.json`).

| Option | Default | Meaning |
|---|---|---|
| `-e`, `--epsilon` | 50 | A random swap is kept if the team totals end up within this many points |
| `-n`, `--iterations` | 500 | Number of random swaps to try |
| `--seed` | none | Random seed, for repeatable results |
| `--gm-cutoff`, `--ch-cutoff` | 972, 1567 | Lowest LP in Grandmaster and Challenger on your server |
| `--no-save` | off | Don't remember the players entered this time |

## Rank-to-score model (`team_balancer/ladder.py`)

Ranks are not evenly spaced in skill. The share of players in each division is very uneven, so a model that treats "one division up" as a fixed step misjudges players at the extremes.

1. For every division from Iron IV to Diamond I, the cumulative share of ranked players at or below the top of that division is computed from ladder counts (16.4 million ranked Solo/Duo players across all regions, October 2026, via [LoLValue](https://lolvalue.com/lol-rank-distribution)).
2. Each share is converted to a z-score with the inverse normal CDF (`statistics.NormalDist`), treating skill as normally distributed.
3. The z-scores are mapped linearly onto 0–60. The bottom of Iron IV has a share of 0 (z = −∞), so it is extrapolated by assuming Iron IV spans the same z-width as Iron III.
4. LP interpolates linearly within a division.
5. Master, Grandmaster and Challenger have no divisions, so LP is mapped onto 60–70, 70–80 and 80–95 using the LP cutoffs, and clamped to each tier's range.

## Balancing algorithm (`team_balancer/balancer.py`)

1. **Greedy pairing seed.** Players are sorted by score and taken in pairs. The stronger player of each pair goes to whichever team is currently behind.
2. **Swap walk.** Random cross-team swaps are tried for a set number of iterations. A swap is kept if the team totals stay within the tolerance ε.

### Randomised on purpose, not optimised

The swap walk does not look for the most balanced split, and this is intentional. An optimiser returns the same teams every time for the same lobby, which gets stale quickly in a group that plays together regularly. Instead, the walk treats ε as a fairness bound: any split whose team totals are within ε of each other counts as fair, and the walk picks one of those at random.

Each swap is proposed uniformly at random and undone by the same swap, so the proposals are symmetric. Rejecting every move that leaves the bound turns the walk into a Markov chain whose stationary distribution is uniform over the fair splits it can reach. A check on the ten preset players over 5,000 runs (500 iterations each) bore this out:

| ε | Fair splits | Splits reached | Most frequent split | Uniform share |
|---|---|---|---|---|
| 10 | 11 | 9 | 12.0% | 9.1% |
| 20 | 25 | 19 | 5.8% | 4.0% |
| 50 | 80 | 80 | 1.7% | 1.3% |

ε therefore trades fairness for variety: a smaller ε gives closer games but fewer possible line-ups.

## Preset player scores (`scripts/score_players.py`)

The ten presets (Player A–J) were scored with a separate model built from public op.gg data, with names anonymised:

- Current, peak, flex and last-season ranks are placed on a linear LP ladder and blended, weighted by sample size.
- Flex and last-season ranks are shifted by the median gap to this season's solo rank, **measured on this group** rather than assumed.
- Win rate is shrunk toward 50% with a Beta prior, so a 9–4 record doesn't count as strong evidence.
- Recent form, KDA and kill participation add small, capped adjustments.

Run `python scripts/score_players.py` to reproduce the scores.

## Tests

```bash
python -m unittest -v
```

The tests cover the scale's endpoints, continuity and monotonicity across divisions, apex clamping, input parsing, saved-player storage, and invariants of the balancer: every player is kept, team sizes stay equal, the seed isn't modified, and runs with the same seed give the same result.

## Layout

```
team_balancer/
  ladder.py      rank -> score model and ladder data
  players.py     player entries and the "name, rank" parser
  presets.py     preset players
  store.py       presets + saved players, for name lookup
  balancer.py    greedy seed and swap walk
  cli.py         command-line interface
scripts/score_players.py   op.gg-based scoring model for the presets
examples/lobby.txt         example lobby file
tests/                     unit tests
```

## Known limitations

- The final split is within ε only once at least one swap has been accepted. If the greedy seed is already more than ε apart and no swap brings it within ε, the seed is returned unchanged.
- At small ε, some fair splits can't be reached. The walk moves one swap at a time and never leaves the bound, so a fair split that is only reachable through an unfair intermediate one is never visited (9 of 11 at ε = 10 above).
- The default ε of 50 is loose: for the preset lobby, 80 of the 126 possible splits count as fair. Lower it with `-e` if you want closer games.
- Off-role play isn't modelled, even though in customs it can matter more than rank.
- The weights in the preset model are hand-chosen. They haven't been tested against real match outcomes.
