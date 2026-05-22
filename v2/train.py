"""
Train pipeline:
  1. Train rating systems chronologically.
  2. For each match in [train_start, train_end), build features and
     record the label. The features must be the pre-match snapshot,
     so we re-build ratings AGAIN incrementally while extracting.
  3. Fit logistic regression on (X, y).
  4. Calibrate with isotonic on the most recent slice.
  5. Persist model + ratings state via pickle (stdlib).
"""
from __future__ import annotations
import argparse
import pickle
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from v2.db import init_db
from v2.ratings.glicko2 import Glicko2
from v2.ratings.openskill import OpenSkill
from v2.ratings.form import FormTracker
from v2.ratings.trainer import _parse_date, _roster_at
from v2.features.build import build as build_features, FEATURE_NAMES
from v2.model.logistic import LogReg
from v2.model.isotonic import Isotonic
from v2.model.eval import log_loss, brier, accuracy, \
    expected_calibration_error, reliability_diagram

MODEL_PATH = Path(__file__).resolve().parent / "model_artifacts.pkl"


def _state_snapshot(gl_g, gl_map, os_engine, form):
    return {
        "glicko_global": gl_g,
        "glicko_map": gl_map,
        "openskill": os_engine,
        "form": form,
    }


def _apply_match_updates(r, gl_g, gl_map, os_engine, form, conn):
    """Apply rating updates for a single completed match row (dict)."""
    when = _parse_date(r["date"])
    a, b = r["name_a"], r["name_b"]
    a_won = (r["winner"] == r["team_a"])
    gl_g.update_period({
        a: [(b, 1.0 if a_won else 0.0)],
        b: [(a, 1.0 if not a_won else 0.0)],
    })
    maps = conn.execute(
        "SELECT map_name, winner FROM maps_played "
        "WHERE match_id = ? AND winner IS NOT NULL ORDER BY map_order",
        (r["match_id"],)).fetchall()
    for mp in maps:
        mn = mp["map_name"]
        if not mn:
            continue
        mw = (mp["winner"] == r["team_a"])
        gl_map[mn].update_period({
            a: [(b, 1.0 if mw else 0.0)],
            b: [(a, 1.0 if not mw else 0.0)],
        })
        form.record(a, b, mw, when, map_name=mn, lan=True)
        form.record(b, a, not mw, when, map_name=mn, lan=True)
    form.record(a, b, a_won, when, lan=True)
    form.record(b, a, not a_won, when, lan=True)
    ra = _roster_at(conn, r["team_a"], when)
    rb = _roster_at(conn, r["team_b"], when)
    if len(ra) >= 3 and len(rb) >= 3:
        os_engine.update(ra, rb, a_won)


def train_pipeline(conn, *,
                   train_start: str = "2024-01-01",
                   feature_start: str = "2024-06-01",
                   calib_split: float = 0.15,
                   holdout_days: int = 30,
                   recency_half_life_days: float = 180.0,
                   verbose: bool = True) -> dict:
    """Walk matches, build features at the pre-match moment, fit model.

    - Matches in [train_start, feature_start) update the ratings only
      (warmup; no feature rows generated).
    - Matches in [feature_start, ∞) generate one (X, y) per match.
    - Time-based test holdout: last `holdout_days`.
    - Calibration slice: last `calib_split` of the pre-holdout data.
    - Recency weighting: sample weight = 0.5**(age_days/half_life).
    """
    rows = conn.execute("""
        SELECT m.match_id, m.date, m.team_a, m.team_b,
               m.winner, m.score_a, m.score_b, m.bo, m.lan,
               t1.name AS name_a, t2.name AS name_b
        FROM matches m
        JOIN teams t1 ON t1.team_id = m.team_a
        JOIN teams t2 ON t2.team_id = m.team_b
        WHERE m.winner IS NOT NULL AND m.date >= ?
        ORDER BY m.date ASC
    """, (train_start,)).fetchall()
    rows = [dict(r) for r in rows]
    if not rows:
        raise RuntimeError("no training data; run refresh first")

    gl_g = Glicko2()
    gl_map = defaultdict(Glicko2)
    os_engine = OpenSkill()
    form = FormTracker()

    X, y, dates = [], [], []
    intercept_idx = FEATURE_NAMES.index("intercept")
    n_warmup = 0
    for i, r in enumerate(rows):
        # Warmup: only update ratings, no feature row
        if r["date"] < feature_start:
            _apply_match_updates(r, gl_g, gl_map, os_engine, form, conn)
            n_warmup += 1
            if verbose and n_warmup % 2000 == 0:
                print(f"  warmup: {n_warmup} matches processed")
            continue
        when = _parse_date(r["date"])
        a, b = r["name_a"], r["name_b"]
        a_won = (r["winner"] == r["team_a"])

        # Build features from pre-match state
        state = _state_snapshot(gl_g, dict(gl_map), os_engine, form)
        feats = build_features(state, conn, a, b,
                                at=when,
                                lan=bool(r["lan"]) if r["lan"] is not None else True)
        X.append(feats)
        y.append(1 if a_won else 0)
        dates.append(when)
        _apply_match_updates(r, gl_g, gl_map, os_engine, form, conn)
        if verbose and len(X) % 1000 == 0:
            print(f"  features built for {len(X)} matches (warmup={n_warmup})")

    # Time-based split: last `holdout_days` is the test set; before that,
    # 85% train / 15% calibration.
    if not dates:
        raise RuntimeError("no labeled matches")
    last = dates[-1]
    cutoff_test = last - timedelta(days=holdout_days)
    train_X, train_y, calib_X, calib_y, test_X, test_y = [], [], [], [], [], []
    cutoff_calib_idx = None
    # First pass: separate test set
    pre_X, pre_y = [], []
    for x, yi, d in zip(X, y, dates):
        if d > cutoff_test:
            test_X.append(x); test_y.append(yi)
        else:
            pre_X.append(x); pre_y.append(yi)
    # Then: take last `calib_split` of pre as calibration
    n_pre = len(pre_X)
    n_cal = max(200, int(n_pre * calib_split))
    train_X = pre_X[:n_pre - n_cal]
    train_y = pre_y[:n_pre - n_cal]
    calib_X = pre_X[n_pre - n_cal:]
    calib_y = pre_y[n_pre - n_cal:]

    print(f"  warmup={n_warmup}  train={len(train_X)}  "
          f"calib={len(calib_X)}  test={len(test_X)}")

    # Recency weights for training
    last_train_date = dates[len(pre_X) - 1]
    train_dates = dates[:len(train_X)]
    train_weights = [0.5 ** ((last_train_date - d).days
                              / recency_half_life_days)
                     for d in train_dates]

    d = len(FEATURE_NAMES)
    model = LogReg(n_features=d, l2=3e-4, lr=0.03, epochs=120,
                    batch_size=128, intercept_idx=intercept_idx)
    model.fit(train_X, train_y, sample_weight=train_weights, verbose=True)

    # Calibrate on calib set
    p_cal_raw = model.predict_proba_batch(calib_X)
    iso = Isotonic().fit(p_cal_raw, calib_y)

    # Evaluate on holdout
    p_test_raw = model.predict_proba_batch(test_X) if test_X else []
    p_test_cal = [iso.apply(p) for p in p_test_raw]

    eval_out = {}
    if test_X:
        eval_out = {
            "n_test": len(test_X),
            "raw": {
                "log_loss": log_loss(p_test_raw, test_y),
                "brier": brier(p_test_raw, test_y),
                "accuracy": accuracy(p_test_raw, test_y),
                "ECE": expected_calibration_error(p_test_raw, test_y),
            },
            "calibrated": {
                "log_loss": log_loss(p_test_cal, test_y),
                "brier": brier(p_test_cal, test_y),
                "accuracy": accuracy(p_test_cal, test_y),
                "ECE": expected_calibration_error(p_test_cal, test_y),
            },
        }
        # Baseline: VRS-only (column 8 + intercept)
        # And the always-50% baseline
        p_50 = [0.5] * len(test_y)
        eval_out["baseline_50"] = {"log_loss": log_loss(p_50, test_y),
                                     "brier": brier(p_50, test_y)}

    # Persist
    artifacts = {
        "model": model,
        "isotonic": iso,
        "glicko_global": gl_g,
        "glicko_map": dict(gl_map),
        "openskill": os_engine,
        "form": form,
        "feature_names": FEATURE_NAMES,
        "eval": eval_out,
        "holdout_cutoff": cutoff_test.isoformat(),
        "n_train": len(train_X),
        "n_calib": len(calib_X),
        "n_test": len(test_X),
    }
    with open(MODEL_PATH, "wb") as fh:
        pickle.dump(artifacts, fh)
    print(f"\n  artifacts persisted to {MODEL_PATH}")
    return artifacts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-start", default="2024-01-01")
    ap.add_argument("--holdout-days", type=int, default=30)
    args = ap.parse_args()
    conn = init_db()
    out = train_pipeline(conn,
                          train_start=args.train_start,
                          holdout_days=args.holdout_days)
    print("\n=== EVAL ON HOLDOUT ===")
    e = out["eval"]
    if not e:
        print("(no test set — holdout window has no matches)")
        return
    print(f"  n_test = {e['n_test']}")
    for label in ("raw", "calibrated", "baseline_50"):
        if label in e:
            r = e[label]
            line = f"  {label:<12}"
            for k, v in r.items():
                line += f"  {k}={v:.4f}"
            print(line)
    print("\n  feature weights (after standardization):")
    for nm, w in sorted(zip(FEATURE_NAMES, out["model"].w),
                          key=lambda kv: -abs(kv[1])):
        print(f"    {nm:<25}  {w:+7.3f}")


if __name__ == "__main__":
    main()
