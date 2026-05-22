"""
End-to-end: load trained model + run Monte Carlo for IEM Cologne 2026.

Usage:
    python -m v2.predict                     # 5000 sims, default
    python -m v2.predict --sims 20000        # tighter probabilities
    python -m v2.predict --no-market         # disable market anchor
    python -m v2.predict --anchor 0.3        # heavier market shrinkage
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from v2.db import init_db
from v2.fetch import polymarket
from v2.sim.event import EVENT_START, STAGE1_INVITES, STAGE2_INVITES, \
    STAGE3_INVITES, STAGE1_OPENING, canonical_name
from v2.sim.monte_carlo import run_many
from v2.train import MODEL_PATH

OUT_DIR = Path(__file__).resolve().parent / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HEAD = "═" * 72
SUB  = "─" * 72


def fetch_market() -> dict:
    """Pull current Polymarket outright prices, return {team_name: p}."""
    try:
        raw = polymarket.fetch_cologne_2026()
    except Exception as e:
        print(f"  market fetch failed: {e}", file=sys.stderr)
        return {}
    out = {}
    for r in raw:
        team = canonical_name(r["team"])
        out[team] = r["p"]
    return out


def fmt_pct(d: dict, top: int = None) -> list[str]:
    items = sorted(d.items(), key=lambda kv: -kv[1])
    if top:
        items = items[:top]
    if not items:
        return []
    width = max(len(k) for k, _ in items)
    return [f"  {k:<{width}}  {v:>5.1f}%" for k, v in items]


def print_aggregate(agg: dict, n: int):
    print(HEAD)
    print(f" PICKEMS PREDICTIONS  (Monte Carlo, {n} simulations)")
    print(SUB)

    print("\n CHAMPIONSHIP ODDS  (top 14)")
    for line in fmt_pct(agg["p_champion"], top=14):
        print(line)

    print("\n GRAND FINAL APPEARANCE  (top 14)")
    for line in fmt_pct(agg["p_top2"], top=14):
        print(line)

    print("\n TOP 4  (semifinalists, top 14)")
    for line in fmt_pct(agg["p_top4"], top=14):
        print(line)

    print("\n MAKE PLAYOFFS (top-8 of Stage 3) — ≥5%")
    items = [(t, v) for t, v in agg["p_make_playoffs"].items() if v >= 5.0]
    items.sort(key=lambda kv: -kv[1])
    if items:
        width = max(len(k) for k, _ in items)
        for t, v in items:
            print(f"  {t:<{width}}  {v:>5.1f}%")

    print("\n REACH STAGE 3  (advance from Stage 2)")
    for line in fmt_pct(agg["p_advance_s2"], top=16):
        print(line)

    print("\n REACH STAGE 2  (advance from Stage 1) — Stage-1 teams")
    items = {t: v for t, v in agg["p_advance_s1"].items()
              if t in set(STAGE1_INVITES)}
    for line in fmt_pct(items):
        print(line)

    print()
    print(HEAD)
    print(" PLAYER PERFORMANCE PREDICTIONS")
    print(SUB)
    rated = sorted(agg["player_avg_rating"].items(),
                     key=lambda kv: -kv[1])[:25]
    if rated:
        width = max(len(p) for p, _ in rated)
        print(f"\n PROJECTED AVG HLTV 2.0 RATING  (top 25)")
        for p, r in rated:
            print(f"  {p:<{width}}  {r:>5.3f}")
    print("\n MVP SHARE (best playoff performer across sims) — top 12")
    for line in fmt_pct(agg["mvp_share"], top=12):
        print(line)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-market", action="store_true",
                     help="Don't anchor predictions to Polymarket prior")
    ap.add_argument("--anchor", type=float, default=0.10,
                     help="Market anchor weight in [0,1] (0=ignore market)")
    ap.add_argument("--out", type=str, default="predictions.json")
    args = ap.parse_args()

    if not MODEL_PATH.exists():
        print("ERROR: no trained model at", MODEL_PATH)
        print("       Run `python -m v2.train` first.")
        sys.exit(1)

    conn = init_db()
    market = {} if args.no_market else fetch_market()
    if market:
        print(f"  Polymarket prior loaded ({len(market)} teams):")
        for t, p in sorted(market.items(), key=lambda kv: -kv[1])[:6]:
            print(f"    {t:<22} {p*100:5.1f}%")
    else:
        print("  No market data — running pure model.")

    print(f"\n  Running {args.sims} Monte Carlo simulations "
          f"(seed={args.seed}, market_anchor={args.anchor})...")

    # Wire anchor to predictor via global override + reset caches
    import v2.sim.predict as _pred
    _pred.reset_caches()
    _orig_simulate = _pred.simulate_series
    def _wrapped(*a, **kw):
        kw.setdefault("market_anchor", args.anchor)
        return _orig_simulate(*a, **kw)
    _pred.simulate_series = _wrapped

    agg = run_many(MODEL_PATH, conn, n_sims=args.sims, seed=args.seed,
                   market_priors=market)

    print_aggregate(agg, args.sims)

    out_path = OUT_DIR / args.out
    with open(out_path, "w") as fh:
        json.dump(agg, fh, indent=2, sort_keys=True)
    print(f"\n  Full results written to {out_path}")


if __name__ == "__main__":
    main()
