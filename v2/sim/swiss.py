"""Swiss 3-W / 3-L with Buchholz pairing + no-rematch. Uses v2 predictor."""
from __future__ import annotations
import random
from collections import defaultdict
from datetime import datetime
from .predict import simulate_series


def _pair_bucket(teams, played, buchholz, rng):
    pool = sorted(teams, key=lambda t: (-buchholz[t], rng.random()))
    pairs = []
    while pool:
        top = pool.pop(0)
        for i in range(len(pool) - 1, -1, -1):
            cand = pool[i]
            if cand not in played[top]:
                pool.pop(i)
                pairs.append((top, cand))
                break
        else:
            cand = pool.pop()
            pairs.append((top, cand))
    return pairs


def simulate_swiss(state, conn, teams, *,
                    all_bo3: bool, rng: random.Random,
                    at: datetime, market_priors: dict | None = None) -> dict:
    market_priors = market_priors or {}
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
        buckets = defaultdict(list)
        for t in active:
            buckets[(wins[t], losses[t])].append(t)
        round_pairs = []
        for (w, l), bucket in sorted(buckets.items(),
                                       key=lambda kv: (-kv[0][0], kv[0][1])):
            if len(bucket) < 2:
                continue
            round_pairs.extend(_pair_bucket(bucket, played, buchholz, rng))

        for a, b in round_pairs:
            bo = 3 if (all_bo3 or wins[a] == 2 or wins[b] == 2
                        or losses[a] == 2 or losses[b] == 2) else 1
            result = simulate_series(state, conn, a, b, bo, rng,
                                      at=at,
                                      market_p_a=market_priors.get(a))
            winner = result["winner"]; loser = result["loser"]
            wins[winner] += 1; losses[loser] += 1
            played[a].add(b); played[b].add(a)
            for p, r in result["player_ratings"].items():
                player_ratings[p].append(r)
            matches.append({"round": round_no, "a": a, "b": b, "bo": bo,
                             "winner": winner, "score": result["score"],
                             "maps": result["maps"]})

        for t in active:
            buchholz[t] = sum(wins[o] for o in played[t])
        still = []
        for t in active:
            if wins[t] >= 3:
                advanced.append(t)
            elif losses[t] >= 3:
                eliminated.append(t)
            else:
                still.append(t)
        active = still

    return {"advanced": advanced, "eliminated": eliminated,
             "matches": matches,
             "records": {t: (wins[t], losses[t]) for t in teams},
             "player_ratings": dict(player_ratings)}
