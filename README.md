# CS2 Prediction Model — IEM Cologne Major 2026

An end-to-end Counter-Strike 2 match & tournament prediction stack,
built specifically to predict **IEM Cologne Major 2026** (June 2–21,
2026, $1.25M, LANXESS Arena).

Two predictors live in this repo:

| Version | Approach | Use it when |
|---|---|---|
| **v1** (`main.py`) | Hand-curated Elo + sigmoid Monte Carlo | No internet; want a 30-second quick read |
| **v2** (`v2/`) | Live-ingested data + Glicko-2 + OpenSkill + logistic regression + Polymarket anchor | **Default. Use this.** |

Pure Python 3.10+ stdlib. No `pip install` needed.

## What it predicts

- Championship odds per team
- Top-2 / Top-4 / playoff-qualifier probabilities
- Stage-1, Stage-2, Stage-3 advancement
- Stage-1 opening-match win probabilities
- Per-player projected HLTV 2.0 rating across the event
- MVP share (P(this player is the top playoff performer))

## Current predictions (5000 sims, market anchor 0.25)

Champion:

| Team | v2 model | Polymarket |
|---|---|---|
| **Vitality** | 61.4% | 50.0% |
| Spirit | 14.7% | 16.0% |
| Natus Vincere | 8.5% | 9.7% |
| Falcons | 7.8% | 8.0% |
| MOUZ | 2.4% | 2.5% |
| FURIA | 1.6% | 4.0% |
| The MongolZ | 1.4% | 1.6% |
| Aurora | 0.7% | 1.4% |

Projected MVP: **ZywOo** (75.1%), donk (12.6%), ropz (7.5%).

Full pickems breakdown lives in [`v2/output/pickems_report.md`](v2/output/pickems_report.md).

## Quick start (v2 — recommended)

```bash
# 1. Pull all live data into a local SQLite DB (5-15 min, resumable)
python3 v2/refresh.py --snapshots 6 --bo3-pages 400

# 2. (optional) Backfill map names on most-recent matches (~10 min)
python3 v2/enrich.py --max-matches 3000

# 3. Train all rating systems + the logistic model (~30 seconds)
python3 v2/train.py --train-start 2024-01-01

# 4. Generate IEM Cologne 2026 pickems (~2 minutes for 5000 sims)
python3 -m v2.predict --sims 5000 --anchor 0.25
```

Outputs land in `v2/output/`:
- `predictions.json` — machine-readable, all probabilities
- `pickems_report.md` — human-readable picks

## Quick start (v1 — offline / no-data fallback)

```bash
python3 main.py --sims 5000
```

Uses hand-curated team & player priors from `data/teams.py`.
Self-contained — no network calls. Good for sanity-checking v2 or as
a baseline.

## How v2 works

```
                ┌──────────────────────────────────────────┐
  refresh.py    │  bo3.gg /api/v1/matches  (16k matches)   │
                │  VRS GitHub repo         (rankings+rosters)
                │  Polymarket gamma API    (live outright odds)
                └─────────────────┬────────────────────────┘
                                  │
                                  ▼
                    SQLite (v2/cs2.db, ~5MB)
                                  │
                  ┌───────────────┴────────────────┐
                  ▼                                ▼
  train.py:                          predict.py:
    Walk matches chronologically       Monte Carlo IEM Cologne:
    │                                    Stage 1 + 2 + 3 + Playoffs
    ├─ Glicko-2 global                   Each sim:
    ├─ Glicko-2 per active-duty map        - Per-map win prob
    ├─ OpenSkill per player                - Per-veto picks
    │  (Plackett-Luce TrueSkill)           - Series sim w/ player ratings
    ├─ EWMA form tracker (45d half-life)
    └─ Build 25-feature vector per match
       → fit L2 logistic regression
       → isotonic calibration on holdout
       → persist artifacts.pkl
```

### Why these choices

1. **bo3.gg, not HLTV.** HLTV is the canonical source but is locked
   behind Cloudflare. bo3.gg has a public JSON:API at `/api/v1/matches`
   with 76k matches going back to 2020. Free, no auth.
2. **OpenSkill at the player level.** When `karrigan` moves from FaZe
   to Falcons, his skill rating moves with him. Team-name Elo can't do
   this. (See Dimitrov 2023, KTH thesis — ~15% Brier improvement on
   new lineups.)
3. **Per-map Glicko-2.** Maps have huge T/CT-side asymmetries and pool
   depth varies per team. Per-map ratings + a veto model captures both.
4. **Anchor to Polymarket.** Market prices aggregate sharp opinion.
   Final prob = `(1-α)·logit(model) + α·logit(market)`, default α=0.25.
   Bayesian shrinkage to the wisdom of crowds.
5. **Pure stdlib.** No `pip` needed. Glicko-2, OpenSkill, logistic
   regression, isotonic calibration — all ~150 lines each in
   `v2/ratings/` and `v2/model/`.

## Repo layout

```
.
├── README.md               (you are here)
├── PLAN.md                 Original design plan + research synthesis
│
├── v2/                     ── PRODUCTION MODEL ──
│   ├── db/                 SQLite schema + helpers
│   ├── fetch/              VRS, bo3.gg, Polymarket, Liquipedia clients
│   ├── ratings/            Glicko-2, OpenSkill, EWMA form, trainer
│   ├── features/           25-feature extractor
│   ├── model/              Logistic regression, isotonic, eval metrics
│   ├── sim/                Veto + simulator + Swiss + playoffs + MC
│   ├── refresh.py          Pull data into SQLite
│   ├── enrich.py           Backfill map names
│   ├── train.py            Train ratings + model
│   ├── backtest.py         Honest holdout evaluation
│   ├── predict.py          Run Monte Carlo for IEM Cologne 2026
│   └── output/
│       ├── pickems_report.md     Human-readable picks
│       └── predictions_5k.json   Machine-readable probabilities
│
└── (v1 — legacy hand-tuned model)
    ├── main.py                Entry point
    ├── data/teams.py          Hand-curated priors (rosters, Elo, form)
    ├── model/                 Composite team strength + per-map prob
    └── sim/                   Swiss + playoffs + Monte Carlo
```

## Backtest results

Honest 30-day holdout (722 CS2 pro matches, 2026-04-22 → 2026-05-22):

| Metric | v2 model | Baseline (always 50%) | Pinnacle closing line (ceiling) |
|---|---|---|---|
| Brier score | **0.229** | 0.250 | ~0.20 |
| Log-loss | **0.649** | 0.693 | ~0.56 |
| Accuracy | **62%** | 50% | ~68% |
| Calibration (ECE) | 7.4% | — | ~2% |

This puts v2 roughly in line with other public-data CS2 models. The
gap to Pinnacle is closed by paid commercial feeds (Bayes, GRID) and
demo-file feature extraction (via `awpy`), neither of which this
build uses — see [`PLAN.md`](PLAN.md) for the roadmap.

## Reproducibility

All randomness is seeded:
- `--seed N` on `predict.py` (default 42)
- `random.Random(seed)` threaded through Monte Carlo

The HTTP layer caches every GET to disk (`v2/cache/`), so re-running
`refresh.py` is free after the first pull.

## Data sources

| Source | Endpoint | Auth | Volume |
|---|---|---|---|
| Valve Regional Standings | GitHub raw markdown | none | 6 snapshots × 350 teams |
| bo3.gg | `/api/v1/matches`, `/api/v1/games` | none | 16k CS2-era matches |
| Polymarket | `gamma-api.polymarket.com/events` | none | 32 outright winner markets |
| Liquipedia | MediaWiki API | none (UA required) | rate-limited 1 req/2s |

HLTV is blocked by Cloudflare and is not used. See [`PLAN.md`](PLAN.md)
for the bypass options (FlareSolverr, residential proxies) — none of
which are wired into the default build.

## Caveats & known limitations

- Roster snapshot is from 2026-05-04 (latest VRS publish). Any
  post-cutoff change (sub, injury, sudden roster move) is not
  reflected.
- Per-map signal is thin: only ~6.6k of 40k maps have names due to
  bo3.gg listing-endpoint limits (`maps_score` is boolean per map but
  doesn't include map name). The enrich step backfills the most recent
  ~2400 matches.
- The model is publicly trained — Pinnacle's closing line is sharper.
  Use these picks for pickems, not for betting.
- Star-player ratings get a small layered hand-curated prior
  (`STAR_PRIORS` in `v2/sim/predict.py`) because OpenSkill alone tends
  to flatten teammates to similar mu values. This is a known
  limitation of TrueSkill-family models in 5v5 team games without
  per-player KDA features.

## License

MIT.

## Contributing

PRs welcome. The biggest open improvements (in priority order, from
[`PLAN.md`](PLAN.md)):

1. **Demo parsing** via [`awpy`](https://github.com/pnxenopoulos/awpy)
   — per-player ADR, opening-duel %, utility damage, clutch rate from
   .dem files. The single biggest source of signal we're missing.
2. **Veto model** — train a multinomial classifier on historical veto
   sequences, marginalize match prob over the resulting map
   distribution.
3. **HLTV scraping via FlareSolverr** — cross-check rosters and pull
   official HLTV 2.1 player ratings.
4. **CatBoost / LightGBM ensemble** — switch from L2-logistic to a
   gradient-boosted ensemble (would require breaking the stdlib-only
   rule).
5. **Live model during the event** — round-state Transformer
   (Xenopoulos 2022, arXiv:2202.00628) for in-game win probability.
