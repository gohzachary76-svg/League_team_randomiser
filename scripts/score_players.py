"""Score players from public op.gg profile data, independently of the rank model.

Data: 10 players on the SEA server, read from op.gg on 4 October 2026.
Account names are replaced with Player A-J. Run: python scripts/score_players.py

Method
1. Every rank goes on a linear LP ladder (100 LP per division, Iron IV = 0).
2. Current solo, peak solo, flex and last-season ranks are blended, each
   weighted by the number of games behind it (n / (n + 20)).
3. Flex and last-season ranks are shifted by the median gap to this season's
   solo rank, measured on this group (players with 40+ games in both).
4. Adjustments: win rate shrunk toward 50% (Beta prior, 25 wins + 25 losses),
   recent 20-game form (heavily shrunk), and KDA / kill participation relative
   to the group (capped at +/-30 LP because both depend on role).
5. Score = 1 + LP / 30, clamped to 1-100.
"""
import statistics as st, math, json

TIERS = ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond"]

def ladder(tier, div, lp):
    """Position on a linear LP ladder: 100 LP per division."""
    return TIERS.index(tier) * 400 + (4 - div) * 100 + lp

# solo/peak/flex/hist = (tier, division 1-4, LP); sw/sl and fw/fl = solo and flex wins/losses;
# kda, kp = season KDA and kill participation %; rec = win rate over the last 20 games.
P = {
 "Player A": dict(solo=("Gold",1,2),    sw=99, sl=100, peak=("Platinum",4,21), flex=("Silver",4,87),   fw=95, fl=90,  hist=("Gold",4,73),     kda=1.97, kp=42, rec=0.80),
 "Player B": dict(solo=("Gold",4,35),   sw=48, sl=51,  peak=("Gold",4,63),     flex=("Gold",4,85),     fw=173,fl=167, hist=("Bronze",3,8),    kda=2.29, kp=51, rec=0.50),
 "Player C": dict(solo=("Silver",1,31), sw=7,  sl=6,   peak=("Silver",1,31),   flex=("Gold",2,23),     fw=53, fl=62,  hist=None,              kda=2.29, kp=39, rec=0.55),
 "Player D": dict(solo=("Gold",3,79),   sw=26, sl=18,  peak=("Gold",3,79),     flex=("Gold",4,19),     fw=187,fl=184, hist=("Silver",4,26),   kda=2.69, kp=48, rec=0.50),
 "Player E": dict(solo=("Emerald",4,17),sw=142,sl=131, peak=("Emerald",4,74),  flex=("Platinum",2,88), fw=77, fl=79,  hist=("Gold",2,1),      kda=2.29, kp=48, rec=0.65),
 "Player F": dict(solo=("Emerald",4,6), sw=39, sl=36,  peak=("Emerald",4,23),  flex=("Emerald",1,36),  fw=137,fl=121, hist=("Platinum",4,48), kda=2.85, kp=51, rec=0.55),
 "Player G": dict(solo=("Silver",2,19), sw=47, sl=51,  peak=("Silver",1,45),   flex=("Silver",3,0),    fw=149,fl=136, hist=("Bronze",2,68),   kda=2.58, kp=47, rec=0.50),
 "Player H": dict(solo=("Silver",2,12), sw=28, sl=19,  peak=("Silver",2,12),   flex=("Bronze",4,79),   fw=28, fl=31,  hist=None,              kda=1.79, kp=40, rec=0.65),
 # Level 24, unranked in every queue: no data to score from.
 "Player I": dict(solo=None, sw=0, sl=0, peak=None, flex=None, fw=0, fl=0, hist=None, kda=None, kp=None, rec=None),
 # Unranked in solo this season; their last solo rank is two seasons old, so it is excluded.
 "Player J": dict(solo=None, sw=0, sl=0, peak=None, flex=("Silver",2,95), fw=27, fl=29, hist=None, kda=1.83, kp=40, rec=0.50),
}

def main():
    # Calibrate offsets on this group
    flex_d = [ladder(*p["solo"]) - ladder(*p["flex"]) for p in P.values()
              if p["solo"] and p["flex"] and p["sw"] + p["sl"] >= 40 and p["fw"] + p["fl"] >= 40]
    hist_d = [ladder(*p["solo"]) - ladder(*p["hist"]) for p in P.values()
              if p["solo"] and p["hist"] and p["sw"] + p["sl"] >= 40]
    flex_off, hist_off = st.median(flex_d), st.median(hist_d)
    print(f"flex offset {flex_off} LP, last-season offset {hist_off} LP")

    kdas = [math.log(p["kda"]) for p in P.values() if p["kda"]]
    kps = [p["kp"] for p in P.values() if p["kp"]]
    lk_m, lk_s = st.mean(kdas), st.pstdev(kdas)
    kp_m, kp_s = st.mean(kps), st.pstdev(kps)

    out = []
    for name, p in P.items():
        parts = []
        ns, nf = p["sw"] + p["sl"], p["fw"] + p["fl"]
        if p["solo"]:
            wc = ns / (ns + 20)
            parts += [(ladder(*p["solo"]), wc), (ladder(*p["peak"]), 0.25 * wc)]
        if p["flex"]:
            parts.append((ladder(*p["flex"]) + flex_off, 0.5 * nf / (nf + 20)))
        if p["hist"]:
            parts.append((ladder(*p["hist"]) + hist_off, 0.3 if p["solo"] else 0.15))

        if not parts:
            base, adj, conf = ladder("Iron", 1, 0), 0, "very low"   # new-account guess
        else:
            base = sum(v * w for v, w in parts) / sum(w for v, w in parts)
            w, n = (p["sw"], ns) if ns >= 20 else (p["fw"], nf)
            wr = 500 * (2 * (w + 25) / (n + 50) - 1)                 # shrunk win rate -> LP
            rec = 150 * (2 * (20 * p["rec"] + 10) / 40 - 1)          # recent form, shrunk
            perf = max(-30, min(30, 15 * ((math.log(p["kda"]) - lk_m) / lk_s + (p["kp"] - kp_m) / kp_s)))
            adj = wr + rec + perf
            conf = "high" if ns >= 150 else "medium" if ns >= 40 else "low"

        score = round(max(1, min(100, 1 + (base + adj) / 30)), 1)
        out.append(dict(name=name, score=score, confidence=conf, base_lp=round(base), adjustment_lp=round(adj)))

    for o in sorted(out, key=lambda o: -o["score"]):
        print(f'{o["name"]:<9} {o["score"]:>5}  {o["confidence"]:<8} base {o["base_lp"]:>5} LP, adj {o["adjustment_lp"]:+} LP')
    return out

if __name__ == "__main__":
    main()
