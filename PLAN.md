# v2 Upgrade Plan — Production-Grade CS2 Prediction Model

Synthesizes findings from four parallel research streams (data sources,
academic literature, modeling SOTA, betting markets). Target: a model
whose **Brier score on Pinnacle-close-snapshotted CS2 matches drops
from ~0.25 (current v1) to ≤ 0.21** — i.e. within striking distance of
sharp closing lines.

---

## Where v1 stands

v1 is a hand-curated Elo + sigmoid Monte Carlo with no live data, no
training, no calibration. Its Vitality champion odds (46%) sit close to
Polymarket's 51% — defensible, but driven by priors, not learning.

**Hard ceiling on the current architecture:** ~0.24 Brier. It cannot
absorb new evidence between now and June 2.

## What "best possible" actually looks like

From the literature and betting research:

| Component | Pinnacle close | Public model SOTA | v1 (us) | Target v2 |
|---|---|---|---|---|
| Brier (BO3 ML) | 0.20–0.21 | 0.22–0.24 | ~0.25 | **≤ 0.21** |
| Log-loss | 0.55–0.57 | 0.58–0.61 | ~0.65 | **≤ 0.58** |
| ECE | <2% | ~3–5% | unknown | **<3%** |
| CLV vs Pinnacle close | 0 (it *is* the close) | usually negative | n/a | **≥ 0 in tier-2** |

A model that beats Pinnacle's close *overall* is exceptional and lives
inside betting syndicates — public stacks rarely manage it. But beating
the *opener* and matching the close is a realistic goal with the stack
below, and is more than enough to dominate pickems.

---

## Phased plan

### Phase 0 — Environment prep (½ day)
- Install Python toolchain: pip via `get-pip.py`, then `uv` for fast deps
- Pin dependencies in `pyproject.toml`:
  `lightgbm`, `catboost`, `pymc`, `numpy`, `pandas`, `polars`,
  `duckdb`, `scikit-learn`, `openskill`, `awpy`, `mwparserfromhell`,
  `httpx`, `playwright`, `flaresolverr-py`, `tenacity`, `pydantic`,
  `typer`, `rich`
- Bring up **FlareSolverr** in Docker (one-line `docker run`)
- Storage: **DuckDB** file at `data/cs2.duckdb` — fast columnar OLAP,
  zero-server, perfect for ~1M match-rows
- **Deliverable:** `make setup` brings everything up; `make smoke` runs
  a 200-sim sanity test of v1.

### Phase 1 — Data pipeline (3–5 days, the moat)
Four ingestion modules, each idempotent and cached:

1. **VRS** (`data/sources/vrs.py`) — clone
   `ValveSoftware/counter-strike_regional_standings`, parse the JSON
   snapshots, write to `vrs_history(team_id, date, region, points,
   rank)`. *Canonical, free, zero risk.*
2. **Liquipedia** (`data/sources/liquipedia.py`) — MediaWiki API with
   `User-Agent` + `mwparserfromhell`. Tables to fill:
   `teams`, `players`, `roster_history`, `tournaments`, `event_brackets`.
3. **HLTV** (`data/sources/hltv.py`) — `httpx` through FlareSolverr proxy,
   `>3s` between requests, exponential backoff. Endpoints:
   match results, results-by-event, lineups, vetoes, HLTV 2.1 player
   stats. Persist raw HTML to disk so each URL is scraped once.
4. **Leetify** (`data/sources/leetify.py`) — undocumented `api.leetify.com`
   for per-player aim/utility/positioning scores. Throttle to 1 req/s.
5. **Demos** (`data/sources/demos.py`) — download `.dem` files from HLTV
   match pages, parse with **awpy v2** (which wraps `demoparser2`).
   Output one Parquet file per match into `data/demos/`. This is where
   the durable signal lives.
6. **Odds** (`data/sources/odds.py`) — The Odds API
   (`markets=h2h,outrights`, sport=`csgo`) free tier first; snapshot
   Pinnacle openers + closers per match. Polymarket as redundant prior.

**Schema (DuckDB):**
```
teams         (team_id pk, name, region, hltv_id, liquipedia_slug)
players       (player_id pk, handle, real_name, country, hltv_id)
roster        (team_id, player_id, start_date, end_date, role)
matches       (match_id pk, event_id, date, team_a, team_b, bo,
               winner, score_a, score_b, lan, online, prize_pool)
maps_played   (match_id, map_order, map_name, side_first, score_a,
               score_b, t_rounds_a, ct_rounds_a, ct_rounds_b, t_rounds_b)
vetoes        (match_id, step, team, action, map_name)
demos         (match_id, map_order, parquet_path, parsed_at)
demo_player_round (match_id, map_order, round, player_id,
                   adr, kast_flag, opening_kill, opening_death,
                   trade_kill, util_dmg, flash_assists, multikill_n,
                   clutch_attempted, clutch_won, eco_state)
vrs_history   (team_id, date, region, points, rank)
odds          (match_id, book, opened_at, closed_at, p_a_open,
               p_a_close, margin)
```

**Deliverable:** `python -m cs2.ingest refresh` (Typer CLI) pulls
everything updated since last run.

### Phase 2 — Rating systems (2 days)
1. **OpenSkill (Plackett-Luce TrueSkill)** at the **player** level.
   Team rating = sum of starter skills. This is the academic-consensus
   fix for roster churn — Dimitrov 2023 reports ~15% Brier improvement
   over team-name Elo on first-10-games-of-new-lineup.
2. **Per-map Glicko-2** at the team level: nine separate ratings
   (Mirage, Inferno, Nuke, Ancient, Anubis, Dust2, Train, +rotating
   pool). Exponential decay with **half-life 40d** for LAN, **20d** for
   online.
3. **VRS snapshot** ingested directly as a feature (do not recompute).
4. **Whole-History Rating (WHR)** as an alternative aggregator for
   sensitivity analysis.

**Deliverable:** `cs2.ratings.snapshot(date)` returns a dataframe with
one row per team and columns for every rating system.

### Phase 3 — Feature engineering (3–4 days)
~60 features per matchup, grouped:

- **Skill differentials:** OpenSkill μ diff, OpenSkill σ sum (uncertainty),
  per-map Glicko-2 diff (for each map in the predicted veto path),
  VRS-points diff, HLTV-rank diff.
- **Form:** 30/60/90-day rolling win%, EWMA win% (half-life 40d),
  separately LAN-only and online-only.
- **Roster:** days_with_lineup, n_player_changes_90d, avg_player_tenure,
  igl_change_flag, awp_change_flag.
- **Map pool:** count of maps with ≥55% recent win-rate, count of
  "permabanned" maps, predicted veto outcome (Phase 4).
- **Side rates:** per-map T% and CT% (60-day window), opp's side rate
  on each map.
- **Demo-derived rolling (60d windows):** opening-duel win %,
  trade-kill rate, utility damage / round, flashes-leading-to-kill,
  eco-round conversion %, multi-kill rate, clutch-attempt rate,
  clutch-conversion %.
- **Player-level Leetify:** team-average aim, utility, positioning
  scores; star-player (max) and weakest (min) ratings.
- **Context:** LAN flag, days_on_site, timezone_delta, prize_pool_log,
  stage_of_event, H2H last 180 days (wins/losses/maps).
- **Market prior:** Pinnacle opener implied prob (devigged, power
  method); Polymarket prior; included as a feature so the model can
  learn how much to trust it.

### Phase 4 — Veto / map distribution model (2 days)
Treat veto as **sequential multinomial classification**: at each veto
step (Bo3 = 6 actions, Bo5 = 4), predict P(team picks/bans map_i |
remaining pool, team identities, map ratings, historical veto patterns).

- **Model:** LightGBM multinomial per veto position, sharing a feature
  layout. Cheap, ~5 min to train, ~80% top-1 accuracy on historical
  HLTV veto data.
- **Output:** map probability distribution → marginalize the match
  outcome model over it. This replaces v1's deterministic affinity-based
  veto.
- **Stretch:** Sloan-2023-style regret-matching to find optimal veto
  strategy and quantify "veto edge" — a feature on its own.

### Phase 5 — Match outcome ensemble (4 days)
Three component models, then stacked:

1. **CatBoost** on the ~60-feature vector. Handles high-cardinality
   categoricals (team, event, map) natively. Primary model.
2. **Bayesian hierarchical** (PyMC) with partial pooling:
   `team → map → side`. Equivalent of the Dixon-Coles soccer model.
   Slower to fit; provides well-calibrated uncertainty and
   interpretable coefficients.
3. **Logistic on rating diffs only** (OpenSkill + per-map Glicko-2 +
   VRS). Robust baseline; useful when teams have <10 recent games.

**Stacker:** logistic regression on the three component probabilities
+ Pinnacle opener prob. Trained on time-based CV (no leakage).
**Calibration:** isotonic on a holdout slice; switch to beta calibration
if holdout < 1500 matches.

**Anchor to market:** final `p = sigmoid(α · logit(p_stack) + (1−α) ·
logit(p_pinnacle))` where `α` is learned per-context (higher α when
we have rich H2H + roster history, lower for new lineups). This is
the standard "trust the market until you have edge" trick.

### Phase 6 — Tournament simulator v2 (1–2 days)
Keep the Monte Carlo skeleton from v1 (Swiss + playoffs) but:
- Seed series win probabilities from Phase 5 instead of sigmoid-Elo
- Resample veto each sim from Phase 4 distribution (not deterministic)
- Add explicit bracket-draw uncertainty for stages not yet drawn —
  Stage 2 + Stage 3 use proper Swiss pairing rules, not random
- Use 100k sims with antithetic variates for variance reduction
- Optional: exact tournament-probability computation via
  Brandes 2025 algorithm for top-2 / top-4 (no MC noise on those)

### Phase 7 — Backtesting & evaluation (2 days)
- Training window: HLTV professional matches **2024-01-01 → 2026-03-31**
- Holdout: 2026-04-01 → 2026-05-21 (everything since the VRS cutoff)
- Metrics on holdout: **Brier, log-loss, ECE, accuracy, CLV vs
  Pinnacle close**, reliability diagram
- Specifically backtest IEM Rio 2026, BLAST Spring Final, ESL Pro
  League S21 as held-out events and report pickems hit rate vs
  HLTV crowd
- Acceptance: v2 must beat both v1 and "always pick Pinnacle favorite"
  on log-loss

### Phase 8 — Productionization (1 day)
- Typer CLI:
  `cs2 ingest refresh`, `cs2 ratings update`, `cs2 train`,
  `cs2 predict event <slug>`, `cs2 simulate event <slug> --sims N`,
  `cs2 backtest <window>`, `cs2 report event <slug>`
- Markdown + JSON pickems output (one file per stage, plus a tournament-
  level outright report)
- Cron / GitHub Action to refresh daily
- Reliability tracking: log each prediction with timestamp, post-hoc
  Brier accumulated after the event resolves

### Phase 9 — Stretch goals
- **In-game live model.** Once the event starts, parse demos as they
  become available and run Xenopoulos-style round-state Transformer
  for live win probability. Demo arrival lags by ~5 min; model is
  already published (arXiv:2202.00628).
- **GNN over the player co-play graph.** Players = nodes, edges =
  games-together-in-last-180-days, GAT pooling to a team
  embedding. Promising but data-hungry; treat as research.
- **Bayesian veto MDP.** Solve veto as a finite-horizon game; rare in
  the literature, would be a publishable contribution.

---

## Cost & risk

**Cost ($0 stack is viable):**
- Disk: ~50GB for demos (one Major's worth)
- Compute: laptop is fine; full retrain ~10 min on CPU with LightGBM
- Optional $50/mo: PandaScore + The Odds API for cleaner odds
- Optional $500/mo: GRID partner feed (only if going commercial)

**Risk:**
- **HLTV scraping ToS.** Personal-volume scraping has historically
  been tolerated; commercial redistribution gets you blocked. Cache
  aggressively; never re-fetch.
- **Demo file size.** ~150MB per map. Parse-then-drop.
- **Roster instability.** Karrigan-to-Falcons is recent; cold-start
  for new lineups is the weakest spot of every esports model. Mitigated
  by player-level OpenSkill, not eliminated.
- **My training cutoff (Jan 2026).** Anything I "know" about 2026
  results is from the research subagent's web search and could be
  wrong. The pipeline removes this dependency — once it ingests live
  HLTV data, the model owns its own truth.

---

## Effort estimate

| Phase | Days | Confidence |
|---|---|---|
| 0  Environment | 0.5 | high |
| 1  Data pipeline | 3–5 | medium (HLTV unpredictable) |
| 2  Rating systems | 2 | high |
| 3  Feature engineering | 3–4 | high |
| 4  Veto model | 2 | medium |
| 5  Match outcome ensemble | 4 | high |
| 6  Simulator v2 | 1–2 | high |
| 7  Backtesting | 2 | high |
| 8  Productionization | 1 | high |
| 9  Stretch | open-ended | low |
| **Total to v2 launch** | **~3 weeks calendar / ~70 focused hours** | |

For IEM Cologne specifically (event June 2–21): comfortable timeline
if started this week; Stage 1 predictions land before June 2 with
4+ days of slack.

---

## Recommended immediate next steps

1. **Phase 0**: set up pip + DuckDB + FlareSolverr now — unblocks
   everything.
2. **Phase 1.1 (VRS) + 1.2 (Liquipedia)**: zero ToS risk, easy wins,
   most of the team / roster metadata we need.
3. **Phase 1.5 (Demos)**: download IEM Rio 2026 + ESL Pro League S21
   demos, build the awpy → Parquet pipeline. This is the moat.
4. **Phase 2 + 3**: get OpenSkill + per-map Glicko-2 running on the
   ingested data; engineer features.
5. **Phase 5 + 7**: train CatBoost, backtest, iterate.
6. Add HLTV scraping (Phase 1.3) only after the demo pipeline is
   covering the bulk of the signal.

I'll pause here for your call: which phases do you want me to
implement, and in what order? Default proposal is **Phase 0 → 1 → 2 →
3 → 5 → 7 → 6 → 8**, deferring Phase 4 (veto model) and Phase 9
(stretch) until after a first end-to-end working v2.
