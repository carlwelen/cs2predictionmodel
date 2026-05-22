"""
Match outcome predictor using the trained v2 model.

Given (team_a, team_b) and contextual info, build features and return:
  - per-map win probability (if map specified)
  - implicit map-agnostic Bo1 / Bo3 / Bo5 series win probability
  - sampled series result with simulated maps + player ratings
"""
from __future__ import annotations
import math
import random
from collections import defaultdict
from datetime import datetime
from math import comb

from v2.features.build import build as build_features, FEATURE_NAMES
from v2.sim.event import canonical_name

MAPS = ["Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Dust2", "Train"]

# Caches that survive across sims (state is frozen)
_MAP_PROB_CACHE: dict = {}
_VETO_CACHE: dict = {}
_ROSTER_CACHE: dict = {}


def reset_caches():
    _MAP_PROB_CACHE.clear()
    _VETO_CACHE.clear()
    _ROSTER_CACHE.clear()


def _logit(p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return math.log(p / (1 - p))


def _sig(x):
    if x > 35: return 1.0
    if x < -35: return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def map_win_prob(state, conn, team_a: str, team_b: str, map_name: str, *,
                 at: datetime, lan: bool = True,
                 market_p_a: float | None = None,
                 market_anchor: float = 0.0,
                 use_isotonic: bool = False) -> float:
    """Calibrated P(team_a wins on `map_name`). Cached per inputs.

    market_anchor in [0,1] blends final p = (1-w)·model + w·market in
    log-odds space when market_p_a is provided.

    NB: isotonic calibration is OFF by default — empirically it
    overfit our small calib set and hurt holdout logloss. Use raw
    sigmoid output with optional market anchor instead.
    """
    key = (team_a, team_b, map_name, market_p_a, market_anchor,
            use_isotonic, lan)
    if key in _MAP_PROB_CACHE:
        return _MAP_PROB_CACHE[key]

    feats = build_features(state, conn, team_a, team_b,
                            map_name=map_name, at=at, lan=lan,
                            market_p_a=market_p_a)
    raw = state["model"].predict_proba(feats)
    cal = state["isotonic"].apply(raw) if use_isotonic else raw
    if market_p_a is not None and market_anchor > 0:
        w = market_anchor
        z = (1 - w) * _logit(cal) + w * _logit(market_p_a)
        cal = _sig(z)
    _MAP_PROB_CACHE[key] = cal
    return cal


def veto_maps(state, conn, team_a: str, team_b: str, bo: int,
              rng: random.Random, *, at: datetime) -> list[str]:
    """Veto by per-map glicko: each team bans where their map-rating
    deficit vs opponent is largest. Picks where they're strongest."""
    key = (team_a, team_b, bo)
    if key in _VETO_CACHE:
        return list(_VETO_CACHE[key])
    gl_map = state["glicko_map"]

    def edge(team, m):
        gm = gl_map.get(m)
        if not gm:
            return 0.0
        return gm.get(team).mu - gm.get(team_b if team == team_a else team_a).mu

    available = list(MAPS)
    if bo == 1:
        # Decider only
        return [max(available, key=lambda m: edge(team_a, m) + edge(team_b, m))]
    bans = 2 if bo == 3 else 1
    turn_a = True
    for _ in range(bans * 2):
        if turn_a:
            ban = min(available, key=lambda m: edge(team_a, m))
        else:
            ban = min(available, key=lambda m: edge(team_b, m))
        available.remove(ban)
        turn_a = not turn_a
    picks = []
    needed = bo - 1
    turn_a = True
    for _ in range(needed):
        if turn_a:
            pick = max(available, key=lambda m: edge(team_a, m))
        else:
            pick = max(available, key=lambda m: edge(team_b, m))
        available.remove(pick)
        picks.append(pick)
        turn_a = not turn_a
    decider = max(available, key=lambda m: edge(team_a, m) + edge(team_b, m))
    picks.append(decider)
    _VETO_CACHE[key] = picks
    return list(picks)


def simulate_series(state, conn, team_a: str, team_b: str, bo: int,
                     rng: random.Random, *,
                     at: datetime, lan: bool = True,
                     market_p_a: float | None = None,
                     market_anchor: float = 0.10) -> dict:
    target = bo // 2 + 1
    maps = veto_maps(state, conn, team_a, team_b, bo, rng, at=at)
    a_wins = b_wins = 0
    log = []

    # Player ratings: read current rosters from DB once
    roster_a = _current_roster(conn, team_a)
    roster_b = _current_roster(conn, team_b)
    player_perf = {p: [] for p in roster_a + roster_b}

    os_engine = state["openskill"]
    # strength_delta on the per-team-mean scale (~0-5 typical units of mu)
    mean_a = (sum(os_engine.get(p).mu for p in roster_a) / len(roster_a)
              if roster_a else 25.0)
    mean_b = (sum(os_engine.get(p).mu for p in roster_b) / len(roster_b)
              if roster_b else 25.0)
    # Normalize against the OpenSkill baseline (25 ± a few units)
    strength_delta = (mean_a - mean_b) / 20.0

    for m in maps:
        if a_wins == target or b_wins == target:
            break
        p_a = map_win_prob(state, conn, team_a, team_b, m,
                            at=at, lan=lan,
                            market_p_a=market_p_a,
                            market_anchor=market_anchor)
        winner = team_a if rng.random() < p_a else team_b
        if winner == team_a:
            a_wins += 1
        else:
            b_wins += 1
        log.append((m, winner))

        # Sample per-player ratings.
        # base = HLTV-2 prior; small situational adjustment for skill gap
        # winner +0.04 / loser -0.04; per-player noise sigma=0.18.
        bump_a = 0.04 if winner == team_a else -0.04
        bump_b = 0.04 if winner == team_b else -0.04
        for p in roster_a:
            base = _player_prior(os_engine, p) + 0.02 * strength_delta + bump_a
            player_perf[p].append(rng.gauss(base, 0.18))
        for p in roster_b:
            base = _player_prior(os_engine, p) - 0.02 * strength_delta + bump_b
            player_perf[p].append(rng.gauss(base, 0.18))

    winner = team_a if a_wins > b_wins else team_b
    return {
        "winner": winner,
        "loser": team_b if winner == team_a else team_a,
        "score": (a_wins, b_wins),
        "maps": log,
        "player_ratings": {p: sum(v) / len(v)
                            for p, v in player_perf.items() if v},
    }


def _current_roster(conn, team_name: str) -> list[str]:
    if team_name in _ROSTER_CACHE:
        return list(_ROSTER_CACHE[team_name])
    rows = conn.execute("""
        SELECT p.handle FROM roster r
        JOIN players p ON p.player_id = r.player_id
        JOIN teams t ON t.team_id = r.team_id
        WHERE t.name = ? ORDER BY r.start_date DESC LIMIT 5
    """, (team_name,)).fetchall()
    out = [r["handle"] for r in rows]
    _ROSTER_CACHE[team_name] = out
    return list(out)


def _player_prior(os_engine, handle: str) -> float:
    """Convert OpenSkill mu (≈25 baseline) to HLTV-2.0-scale rating.

    HLTV's top players sit ~1.20-1.35 long-term, with single-event peaks
    ~1.50. Average pro ~1.00, weakest tier-S regulars ~0.85.
    OpenSkill mu typically spans 22-38 across all our players. We map:
        mu=25 → 1.00, mu=33 → 1.20 (so /40 in the denominator)
    Then layer hand-curated STAR_PRIORS for known elites & IGLs.
    """
    p = os_engine.players.get(handle)
    base = 1.0 if not p else 1.0 + (p.mu - 25.0) / 40.0
    bonus = STAR_PRIORS.get(handle, 0.0)
    return max(0.70, min(1.50, base + bonus))


# Hand-curated star ratings layered on top of OpenSkill. Calibrated to
# trailing-6-month HLTV 2.1 ratings (as known publicly). These are
# differentiators — without them, OpenSkill flattens all 5 players on
# a team to nearly identical ratings.
STAR_PRIORS = {
    # Tier 1 (>1.20 long-term)
    "ZywOo": 0.18, "donk": 0.16, "m0NESY": 0.10, "ropz": 0.08,
    # Tier 2 stars
    "NiKo": 0.07, "sh1ro": 0.07, "flameZ": 0.06, "KSCERATO": 0.05,
    "b1t": 0.05, "torzsi": 0.04, "EliGE": 0.04, "magixx": 0.03,
    "XANTARES": 0.03, "blameF": 0.03, "biguzera": 0.03, "Tauson": 0.03,
    "w0nderful": 0.03, "bLitz": 0.03, "Techno": 0.02, "phzy": 0.02,
    "zont1x": 0.02, "Jimpphat": 0.02, "kensizor": 0.02,
    # IGLs / supports (typically score lower)
    "apEX": -0.07, "FalleN": -0.04, "karrigan": -0.05,
    "Aleksib": -0.04, "HooXi": -0.08, "Boombl4": -0.06,
    "siuhy": -0.04, "dexter": -0.05, "tabseN": -0.02,
    "nitr0": -0.02, "Snax": -0.04, "MAJ3R": -0.05, "v$m": -0.04,
    "MoDo": -0.03, "Rainwaker": -0.05, "dgt": -0.04, "JBa": -0.03,
    "s1zzi": -0.03, "C4LLM3SU3": -0.03, "doc": -0.03,
    "GUM": -0.04, "story": -0.03, "tN1R": -0.03,
}


def series_win_prob(state, conn, team_a: str, team_b: str, bo: int,
                     *, at: datetime, lan: bool = True,
                     market_p_a: float | None = None,
                     market_anchor: float = 0.10) -> float:
    """Closed-form P(a wins Bo) assuming per-map prob is the mean across
    the veto path. Approximation; the Monte Carlo elsewhere is exact."""
    rng = random.Random(0)
    maps = veto_maps(state, conn, team_a, team_b, bo, rng, at=at)
    probs = [map_win_prob(state, conn, team_a, team_b, m,
                            at=at, lan=lan,
                            market_p_a=market_p_a,
                            market_anchor=market_anchor)
             for m in maps]
    p = sum(probs) / len(probs)
    target = bo // 2 + 1
    total = 0.0
    for losses in range(target):
        total += comb(target + losses - 1, losses) \
                  * (p ** target) * ((1 - p) ** losses)
    return total
