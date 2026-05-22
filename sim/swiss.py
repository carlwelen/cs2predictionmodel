"""
Swiss stage simulator (3-win / 3-loss elimination).

Stage 1 + Stage 2 use Bo1 for non-decider matches and Bo3 for any match
that would advance or eliminate a team (HLTV "high-stakes" rule).
Stage 3 uses Bo3 throughout — a first for a CS2 Major (per ESL's announced
format for Cologne 2026).

Pairing rule: within each W-L bucket, teams are sorted by Buchholz
(sum of opponents' wins) descending, then highest plays lowest, with a
no-rematch constraint enforced where possible.
"""

import random
from collections import defaultdict
from model.predict import simulate_series


def _pair_bucket(teams: list[str], played: dict, buchholz: dict, rng: random.Random):
    """Pair teams within one W-L bucket, no-rematch where possible."""
    pool = sorted(teams, key=lambda t: (-buchholz[t], rng.random()))
    pairs = []
    while pool:
        top = pool.pop(0)
        # Walk from bottom up looking for someone we haven't played
        for i in range(len(pool) - 1, -1, -1):
            cand = pool[i]
            if cand not in played[top]:
                pool.pop(i)
                pairs.append((top, cand))
                break
        else:
            # Forced rematch
            cand = pool.pop()
            pairs.append((top, cand))
    return pairs


def simulate_swiss(teams: list[str], all_bo3: bool, rng: random.Random) -> dict:
    """
    Run one Swiss stage. Returns:
      {
        "advanced": [team, ...],     # 3-x finishers
        "eliminated": [team, ...],   # x-3 finishers, in order eliminated
        "matches": [ {round, a, b, bo, result}, ... ],
        "records": {team: (wins, losses)},
        "player_ratings": {player: [rating, ...]},
      }
    """
    wins = defaultdict(int)
    losses = defaultdict(int)
    played = defaultdict(set)
    buchholz = defaultdict(int)
    matches = []
    advanced = []
    eliminated = []
    player_ratings = defaultdict(list)

    active = list(teams)
    round_no = 0

    while active:
        round_no += 1
        # Bucket by current record
        buckets = defaultdict(list)
        for t in active:
            buckets[(wins[t], losses[t])].append(t)

        round_pairs = []
        for (w, l), bucket in sorted(buckets.items(), key=lambda kv: (-kv[0][0], kv[0][1])):
            if len(bucket) < 2:
                # Odd team out — should not happen with 16-team Swiss, but
                # if it does, float them down to the next bucket.
                continue
            round_pairs.extend(_pair_bucket(bucket, played, buchholz, rng))

        for a, b in round_pairs:
            # Bo3 if (a) Stage 3 (all_bo3), or (b) either team is one win
            # away from advancing or one loss away from elimination.
            bo = 3 if (all_bo3 or wins[a] == 2 or wins[b] == 2
                       or losses[a] == 2 or losses[b] == 2) else 1
            result = simulate_series(a, b, bo, rng)
            winner = result["winner"]
            loser  = result["loser"]
            wins[winner] += 1
            losses[loser] += 1
            played[a].add(b)
            played[b].add(a)

            for p, r in result["player_ratings"].items():
                player_ratings[p].append(r)

            matches.append({
                "round": round_no, "a": a, "b": b, "bo": bo,
                "winner": winner, "score": result["score"],
                "maps": result["maps"],
            })

        # Update Buchholz
        for t in active:
            buchholz[t] = sum(wins[o] for o in played[t])

        # Move 3-x and x-3 out
        still = []
        for t in active:
            if wins[t] >= 3:
                advanced.append(t)
            elif losses[t] >= 3:
                eliminated.append(t)
            else:
                still.append(t)
        active = still

    return {
        "advanced": advanced,
        "eliminated": eliminated,
        "matches": matches,
        "records": {t: (wins[t], losses[t]) for t in teams},
        "player_ratings": dict(player_ratings),
    }
