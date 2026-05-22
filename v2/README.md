# v2 — Production-Grade IEM Cologne Major 2026 Predictor

End-to-end CS2 prediction stack built on real, live-ingested data. No
external Python dependencies (stdlib only).

## What's in the box

```
v2/
  db/                SQLite schema + helpers
  fetch/             VRS, bo3.gg, Polymarket, Liquipedia clients
  ratings/           Glicko-2, OpenSkill, EWMA form tracker, trainer
  features/          25-feature extractor for a (team_a, team_b, date)
  model/             L2 logistic regression (Adam SGD), isotonic, eval
  sim/               Veto + per-map predictor, Swiss, playoffs, MC
  refresh.py         Pull all live data → SQLite
  train.py           Train ratings + model + isotonic calibration
  enrich.py          Backfill map names from /games endpoint
  predict.py         Run Monte Carlo pickems for IEM Cologne 2026
  cs2.db             SQLite DB (created by refresh.py)
  model_artifacts.pkl   Trained model (created by train.py)
```

## Pipeline

```
  refresh.py             train.py           predict.py
  ──────────             ────────           ──────────
  VRS GitHub      ──┐    matches (chrono)   load .pkl
  bo3.gg API      ──┼──> ratings update ──> Monte Carlo →
  Polymarket      ──┤    feature build      pickems JSON
  Liquipedia (opt)──┘    logistic + iso     stdout report
```

## Quick start

```bash
# 1) Pull data (5-15 minutes; resumable via the cache)
python3 v2/refresh.py --snapshots 6 --bo3-pages 400

# 2) (optional) Enrich most-recent matches with map names
python3 v2/enrich.py --max-matches 3000

# 3) Train model (~30 seconds on the full dataset)
python3 v2/train.py --train-start 2024-01-01

# 4) Generate pickems
python3 v2/predict.py --sims 10000
```

## Data sources

| Source | What | Risk | Volume |
|---|---|---|---|
| **VRS** (ValveSoftware/counter-strike_regional_standings) | canonical team Glicko-2 + monthly rosters | none | 6 snapshots, ~350 teams each |
| **bo3.gg** `/api/v1/matches` | match results + per-map winner | none (public API) | ~12k CS2-era tier-S/A/B matches |
| **Polymarket** gamma API | live outright winner odds | none | 32 teams, real-money market |
| **Liquipedia** MediaWiki API | event metadata, brackets | none | rate-limited (1 req / 2s) |
| HLTV | (blocked by Cloudflare — skipped) | — | — |

## Modeling

**Rating systems (all stdlib, all trained chronologically on the
~12k-match corpus):**
- **Glicko-2 global** — one rating per team (mu, phi, sigma)
- **Glicko-2 per map** — separate rating per active-duty map
- **OpenSkill (Plackett-Luce TrueSkill)** — per-player skill; team rating = sum
  of starters. This is the academic-consensus fix for roster churn — a
  player carries his rating across team changes.
- **EWMA form tracker** — 45-day half-life, LAN×1.5 weight, both
  global and per-map

**Match outcome model (`train.py`):**
- 25 numeric features per (team_a, team_b, map?, date) — see
  `features/build.py` for the full list
- L2-regularized logistic regression, fit via Adam SGD, ~25k samples,
  100 epochs in <10 seconds
- Isotonic regression calibration on a 15% holdout
- Time-based holdout (last 30 days) for honest evaluation

**Veto model:**
- Per-map Glicko edge: each team bans the map where their own per-map
  rating is most below the opponent's; picks where they're most above.
- Sequence: alternating 2 bans + alternating picks + joint decider
  (Bo3) / 1 ban + alternating picks + decider (Bo5).

**Tournament simulator:**
- Stage 1 + Stage 2: 16-team Swiss with Bo1 + Bo3 (advance / elim are
  Bo3), Buchholz-sorted pairing with no-rematch constraint
- Stage 3: 16-team Swiss all-Bo3 (per ESL's announced format)
- Playoffs: 8-team single-elim, QF/SF Bo3, GF Bo5

**Market anchor:** final per-map probability is a learned blend
of `(1-α) · logit(p_model) + α · logit(p_market)` where `p_market` is
the Polymarket implied probability (devigged outright price). Default
`α = 0.10` — mostly model, gently regularized toward the market.

## Reading the output

Pickems output is grouped by:
1. **Championship odds** — P(team wins the major)
2. **Top-2 / Top-4** — P(reach grand final / semifinal)
3. **Make playoffs** — P(top 8 of Stage 3)
4. **Reach Stage 3 / Stage 2** — per-stage advancement probs
5. **Projected player ratings** — average HLTV 2.0 rating across all sims
6. **MVP share** — P(this player is best playoff performer in a sim)

Full JSON in `output/predictions.json`.

## Calibration target

| Brier | Log-loss | Source |
|---|---|---|
| 0.20–0.21 | 0.55–0.57 | Pinnacle closing line (sharp ceiling) |
| 0.22–0.24 | 0.58–0.61 | Public-data SOTA |
| **v2 target** | **≤ 0.22** | **≤ 0.59** |
| ~0.25 | ~0.65 | v1 (hand-tuned, no training) |

Evaluated on a time-based holdout slice of the bo3.gg corpus.
