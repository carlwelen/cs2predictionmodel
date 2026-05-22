"""
Backtest: re-train ratings chronologically up to cutoff, then evaluate
each holdout match using a true pre-match snapshot.

Honest evaluation (no data leak from the saved artifact).
"""
from __future__ import annotations
import argparse
import pickle
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from v2.db import init_db
from v2.train import MODEL_PATH, _apply_match_updates, _parse_date, \
    _state_snapshot
from v2.features.build import build as build_features, FEATURE_NAMES
from v2.ratings.glicko2 import Glicko2
from v2.ratings.openskill import OpenSkill
from v2.ratings.form import FormTracker
from v2.model.eval import log_loss, brier, accuracy, \
    expected_calibration_error, reliability_diagram


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout-days", type=int, default=30)
    ap.add_argument("--train-start", default="2024-01-01")
    args = ap.parse_args()

    with open(MODEL_PATH, "rb") as fh:
        art = pickle.load(fh)
    model = art["model"]

    conn = init_db()
    rows = conn.execute("""
        SELECT m.match_id, m.date, m.team_a, m.team_b,
               m.winner, t1.name AS name_a, t2.name AS name_b,
               m.bo, m.lan, m.score_a, m.score_b
        FROM matches m
        JOIN teams t1 ON t1.team_id = m.team_a
        JOIN teams t2 ON t2.team_id = m.team_b
        WHERE m.winner IS NOT NULL AND m.date >= ?
        ORDER BY m.date ASC
    """, (args.train_start,)).fetchall()
    rows = [dict(r) for r in rows]
    last_date = _parse_date(rows[-1]["date"])
    cutoff = last_date - timedelta(days=args.holdout_days)
    print(f"Cutoff: {cutoff.date()} (holdout = last {args.holdout_days} days)")

    # Replay matches up to cutoff to rebuild rating state cleanly
    gl_g = Glicko2()
    gl_map = defaultdict(Glicko2)
    os_engine = OpenSkill()
    form = FormTracker()

    pre_count = 0
    for r in rows:
        if _parse_date(r["date"]) > cutoff:
            break
        _apply_match_updates(r, gl_g, gl_map, os_engine, form, conn)
        pre_count += 1
        if pre_count % 2000 == 0:
            print(f"  replayed {pre_count} matches")
    print(f"  rating state built from {pre_count} matches")

    # Now eval the holdout — predict using the snapshot, then update
    # (so we don't leak future matches when predicting later matches)
    raw_probs, y = [], []
    n_holdout = 0
    for r in rows:
        when = _parse_date(r["date"])
        if when <= cutoff:
            continue
        state = _state_snapshot(gl_g, dict(gl_map), os_engine, form)
        feats = build_features(state, conn, r["name_a"], r["name_b"],
                                at=when,
                                lan=bool(r["lan"]) if r["lan"] is not None
                                       else True)
        p = model.predict_proba(feats)
        raw_probs.append(p)
        y.append(1 if r["winner"] == r["team_a"] else 0)
        _apply_match_updates(r, gl_g, gl_map, os_engine, form, conn)
        n_holdout += 1
    print(f"  evaluated {n_holdout} holdout matches")

    print()
    p_50 = [0.5] * len(y)
    print("METRICS (honest, no data leak):")
    print(f"  baseline_50  : log_loss={log_loss(p_50, y):.4f}  "
          f"brier={brier(p_50, y):.4f}")
    print(f"  v2 model     : log_loss={log_loss(raw_probs, y):.4f}  "
          f"brier={brier(raw_probs, y):.4f}  "
          f"acc={accuracy(raw_probs, y):.4f}  "
          f"ECE={expected_calibration_error(raw_probs, y):.4f}")
    print()
    print("RELIABILITY DIAGRAM")
    rd = reliability_diagram(raw_probs, y, n_bins=10)
    max_n = max(b["n"] for b in rd) if rd else 1
    for r in rd:
        bar = "█" * int(r["n"] / max_n * 30) if r["n"] else ""
        print(f"  bin {r['bin']:>2}  n={r['n']:>4}  "
              f"avg_pred={r['avg_p']:.3f}  actual={r['avg_y']:.3f}  {bar}")


if __name__ == "__main__":
    main()
