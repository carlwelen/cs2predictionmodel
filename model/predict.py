"""
Win-probability model.

Given two teams (a, b), produce:
  - per-map win probability for `a`
  - Bo3 / Bo5 series win probability for `a` after a simulated veto
  - a sampled series result (maps + simulated player ratings)
"""

import math
import random
from data.teams import TEAMS, MAPS
from model.ratings import map_strength, team_strength, expected_player_rating


# Sigmoid steepness: higher = more deterministic outcomes.
# Calibrated against historical HLTV match outcomes — the #1 vs ~#10 map
# win probability sits at ~62-65%, #1 vs #16 at ~75-80%. With the strength
# scale used here (Vitality ≈ 1.25, mid-tier ≈ 1.00, bottom ≈ 0.85),
# K=2.8 puts the top-team vs bottom-team map win at ~78%.
SIGMOID_K = 1.15


def map_win_prob(team_a: str, team_b: str, map_name: str) -> float:
    sa = map_strength(team_a, map_name)
    sb = map_strength(team_b, map_name)
    return 1.0 / (1.0 + math.exp(-SIGMOID_K * (sa - sb)))


def veto_maps(team_a: str, team_b: str, bo: int, rng: random.Random) -> list[str]:
    """
    Deterministic veto: each team bans its weakest remaining map by affinity,
    pick what's left. Bo3 = 2 bans + 3 picks + 2 bans; Bo5 = 1 ban each + 5 picks.
    We just want the *set* of maps that get played, in order.
    """
    pool = list(MAPS)
    pool.sort(key=lambda m: -(TEAMS[team_a]["map_pool"][m] + TEAMS[team_b]["map_pool"][m]))

    aff_a = TEAMS[team_a]["map_pool"]
    aff_b = TEAMS[team_b]["map_pool"]

    if bo == 1:
        # Ban down to one map; alternate starting with the weaker team to be
        # mildly favorable. We just take the highest joint-affinity map.
        return [pool[0]]

    if bo == 3:
        bans_per_side = 2
    elif bo == 5:
        bans_per_side = 1
    else:
        raise ValueError(f"Unsupported best-of: {bo}")

    available = list(MAPS)
    # Team A bans first (lower seed convention), then alternating
    turn_a = True
    for _ in range(bans_per_side * 2):
        if turn_a:
            ban = min(available, key=lambda m: aff_a[m])
        else:
            ban = min(available, key=lambda m: aff_b[m])
        available.remove(ban)
        turn_a = not turn_a

    # Picks: alternate, each side picks their best remaining
    picks = []
    needed = bo - 1            # 2 picks for Bo3, 4 for Bo5
    turn_a = True
    for _ in range(needed):
        if turn_a:
            pick = max(available, key=lambda m: aff_a[m])
        else:
            pick = max(available, key=lambda m: aff_b[m])
        available.remove(pick)
        picks.append(pick)
        turn_a = not turn_a

    # Decider: highest joint affinity left
    decider = max(available, key=lambda m: aff_a[m] + aff_b[m])
    picks.append(decider)
    return picks


def simulate_series(team_a: str, team_b: str, bo: int,
                    rng: random.Random) -> dict:
    """
    Simulate a single match. Returns:
      {
        "winner": str, "loser": str,
        "score": (a_maps, b_maps),
        "maps": [(map_name, winner), ...],
        "player_ratings": { player_handle: rating }
      }
    """
    target = bo // 2 + 1
    maps = veto_maps(team_a, team_b, bo, rng)
    a_wins = b_wins = 0
    log = []
    player_perf = {p: [] for p in TEAMS[team_a]["players"]}
    player_perf.update({p: [] for p in TEAMS[team_b]["players"]})

    str_a = team_strength(team_a)
    str_b = team_strength(team_b)

    for m in maps:
        if a_wins == target or b_wins == target:
            break
        p_a = map_win_prob(team_a, team_b, m)
        winner = team_a if rng.random() < p_a else team_b
        if winner == team_a:
            a_wins += 1
        else:
            b_wins += 1
        log.append((m, winner))

        # Per-map player rating samples (normal noise around expected value).
        # Winners get a small bump, losers a small drag — captures the
        # well-known correlation between map outcome and individual rating.
        bump_a = 0.08 if winner == team_a else -0.08
        bump_b = 0.08 if winner == team_b else -0.08
        for p in TEAMS[team_a]["players"]:
            mu = expected_player_rating(team_a, p, str_b) + bump_a
            player_perf[p].append(rng.gauss(mu, 0.18))
        for p in TEAMS[team_b]["players"]:
            mu = expected_player_rating(team_b, p, str_a) + bump_b
            player_perf[p].append(rng.gauss(mu, 0.18))

    winner = team_a if a_wins > b_wins else team_b
    return {
        "winner": winner,
        "loser":  team_b if winner == team_a else team_a,
        "score":  (a_wins, b_wins),
        "maps":   log,
        "player_ratings": {p: sum(v) / len(v) for p, v in player_perf.items() if v},
    }


def series_win_prob(team_a: str, team_b: str, bo: int) -> float:
    """
    Closed-form-ish series win prob assuming the same per-map probability
    across the series (approximation — true veto-aware prob is computed by
    Monte Carlo elsewhere). Use the average over the veto map set.
    """
    rng = random.Random(0)
    maps = veto_maps(team_a, team_b, bo, rng)
    p = sum(map_win_prob(team_a, team_b, m) for m in maps) / len(maps)

    target = bo // 2 + 1
    # P(a wins Bo(2t-1)) given per-map p
    from math import comb
    total = 0.0
    for losses in range(target):
        total += comb(target + losses - 1, losses) * (p ** target) * ((1 - p) ** losses)
    return total
