"""
IEM Cologne Major 2026 — pickems predictor.

Usage:
    python3 main.py                    # 5000 sims, default seed
    python3 main.py --sims 20000       # more sims = tighter probabilities
    python3 main.py --sims 1 --verbose # print one full bracket walkthrough
"""

import argparse
import json
import os
import sys
from pathlib import Path

# Make project root importable
sys.path.insert(0, str(Path(__file__).resolve().parent))

from data.teams import TEAMS, MAPS
from model.ratings import team_strength, player_aggregate
from model.predict import series_win_prob
from sim.monte_carlo import run_one_tournament, run_many
import random


HEAD = "═" * 72
SUB  = "─" * 72


def fmt_pct(d: dict, top: int = None) -> list[str]:
    items = sorted(d.items(), key=lambda kv: -kv[1])
    if top:
        items = items[:top]
    width = max(len(k) for k, _ in items) if items else 0
    return [f"  {k:<{width}}  {v:>5.1f}%" for k, v in items]


def print_team_ratings():
    print(HEAD)
    print(" TEAM STRENGTH RATINGS  (composite of Elo + HLTV 2.0 + form)")
    print(SUB)
    ranked = sorted(TEAMS.keys(), key=lambda t: -team_strength(t))
    width = max(len(t) for t in ranked)
    print(f"  {'#':>2}  {'Team':<{width}}  {'Tier':<3}  {'Elo':>5}  "
          f"{'Form':>4}  {'Strength':>8}  {'AvgRat':>6}  {'Star':>5}")
    for i, t in enumerate(ranked, 1):
        agg = player_aggregate(t)
        print(f"  {i:>2}  {t:<{width}}  {TEAMS[t]['tier']:<3}  "
              f"{TEAMS[t]['elo']:>5}  {TEAMS[t]['form']:>4.2f}  "
              f"{team_strength(t):>8.3f}  {agg['avg_rating']:>6.3f}  "
              f"{agg['star_rating']:>5.2f}")


def print_opening_match_predictions():
    from data.teams import STAGE1_OPENING
    print()
    print(HEAD)
    print(" STAGE 1 OPENING MATCHUPS  (Bo1)")
    print(SUB)
    for a, b in STAGE1_OPENING:
        # Approximate Bo1 win prob from the average of vetoed maps in a Bo3 sense
        p = series_win_prob(a, b, 1) if False else _bo1_prob(a, b)
        fav, dog = (a, b) if p >= 0.5 else (b, a)
        pf = p if p >= 0.5 else 1 - p
        print(f"  {a:>22}  vs  {b:<22}    →  {fav} {pf*100:5.1f}% / {dog} {(1-pf)*100:5.1f}%")


def _bo1_prob(a, b):
    from model.predict import veto_maps, map_win_prob
    rng = random.Random(0)
    m = veto_maps(a, b, 1, rng)[0]
    return map_win_prob(a, b, m)


def print_aggregate(agg, n):
    print()
    print(HEAD)
    print(f" PICKEMS PREDICTIONS  (Monte Carlo, {n} simulations)")
    print(SUB)

    print("\n CHAMPIONSHIP ODDS (top 12)")
    for line in fmt_pct(agg["p_champion"], top=12):
        print(line)

    print("\n GRAND FINAL APPEARANCE (top-2 finish) — top 12")
    for line in fmt_pct(agg["p_top2"], top=12):
        print(line)

    print("\n TOP 4 (semifinalist) — top 14")
    for line in fmt_pct(agg["p_top4"], top=14):
        print(line)

    print("\n MAKE PLAYOFFS (top-8 of Stage 3) — all teams with ≥5%")
    items = [(t, v) for t, v in agg["p_make_playoffs"].items() if v >= 5.0]
    items.sort(key=lambda kv: -kv[1])
    width = max(len(k) for k, _ in items) if items else 0
    for t, v in items:
        print(f"  {t:<{width}}  {v:>5.1f}%")

    print("\n REACH STAGE 3  (advance from Stage 2) — top 16")
    for line in fmt_pct(agg["p_advance_s2"], top=16):
        print(line)

    print("\n REACH STAGE 2  (advance from Stage 1) — Stage-1 teams only")
    for line in fmt_pct(agg["p_advance_s1"]):
        print(line)

    print()
    print(HEAD)
    print(" PLAYER PERFORMANCE PREDICTIONS")
    print(SUB)

    print("\n PROJECTED AVG HLTV 2.0 RATING  (top 25)")
    rated = sorted(agg["player_avg_rating"].items(), key=lambda kv: -kv[1])[:25]
    # Find team for each player for context
    p_to_team = {p: t for t, td in TEAMS.items() for p in td["players"]}
    width = max(len(p) for p, _ in rated)
    for p, r in rated:
        team = p_to_team.get(p, "?")
        print(f"  {p:<{width}}  ({team:<22})  {r:>5.3f}")

    print("\n MVP SHARE  (best playoff performer across sims) — top 12")
    for line in fmt_pct(agg["mvp_share"], top=12):
        print(line)


def print_one_walkthrough(seed):
    rng = random.Random(seed)
    t = run_one_tournament(rng)
    print()
    print(HEAD)
    print(f" SINGLE TOURNAMENT WALKTHROUGH  (seed={seed})")
    print(SUB)
    for stage_name, key in [("Stage 1", "stage1"), ("Stage 2", "stage2"), ("Stage 3", "stage3")]:
        st = t[key]
        print(f"\n {stage_name}: advanced → {', '.join(st['advanced'])}")
        print(f"          eliminated → {', '.join(st['eliminated'])}")
    print(f"\n Playoff seeds: {', '.join(t['playoff_seeds'])}")
    print(f"\n Playoffs:")
    for m in t["playoffs"]["matches"]:
        s = m["score"]
        print(f"   {m['stage']}: {m['a']:>22}  {s[0]}-{s[1]}  {m['b']:<22}  → {m['winner']}")
    print(f"\n 🏆 CHAMPION: {t['playoffs']['champion']}")
    print(f"    Runner-up: {t['playoffs']['runner_up']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--verbose", action="store_true",
                    help="Print one full bracket walkthrough")
    ap.add_argument("--out", type=str, default="output/predictions.json")
    args = ap.parse_args()

    print_team_ratings()
    print_opening_match_predictions()

    if args.verbose:
        print_one_walkthrough(args.seed)

    print()
    print(f" Running {args.sims} Monte Carlo simulations (seed={args.seed})...")
    agg = run_many(args.sims, seed=args.seed)
    print_aggregate(agg, args.sims)

    # JSON dump
    out_path = Path(__file__).parent / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(agg, f, indent=2, sort_keys=True)
    print(f"\n  Full results written to {out_path}")


if __name__ == "__main__":
    main()
