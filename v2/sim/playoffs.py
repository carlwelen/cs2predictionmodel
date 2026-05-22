"""8-team single-elim with Bo3 / Bo5 final, using v2 predictor."""
from __future__ import annotations
import random
from collections import defaultdict
from datetime import datetime
from .predict import simulate_series


def simulate_playoffs(state, conn, seeded, *,
                      rng: random.Random, at: datetime,
                      market_priors: dict | None = None) -> dict:
    assert len(seeded) == 8
    market_priors = market_priors or {}
    s = seeded
    qf_pairs = [(s[0], s[7]), (s[3], s[4]), (s[1], s[6]), (s[2], s[5])]
    player_ratings = defaultdict(list)
    matches = []

    def collect(r):
        for p, v in r["player_ratings"].items():
            player_ratings[p].append(v)

    qf_winners = []
    for a, b in qf_pairs:
        r = simulate_series(state, conn, a, b, 3, rng,
                              at=at, market_p_a=market_priors.get(a))
        matches.append({"stage": "QF", "a": a, "b": b, "bo": 3,
                         "winner": r["winner"], "score": r["score"],
                         "maps": r["maps"]})
        qf_winners.append(r["winner"])
        collect(r)

    sf_pairs = [(qf_winners[0], qf_winners[1]),
                  (qf_winners[2], qf_winners[3])]
    sf_winners = []
    for a, b in sf_pairs:
        r = simulate_series(state, conn, a, b, 3, rng,
                              at=at, market_p_a=market_priors.get(a))
        matches.append({"stage": "SF", "a": a, "b": b, "bo": 3,
                         "winner": r["winner"], "score": r["score"],
                         "maps": r["maps"]})
        sf_winners.append(r["winner"])
        collect(r)

    a, b = sf_winners
    r = simulate_series(state, conn, a, b, 5, rng,
                          at=at, market_p_a=market_priors.get(a))
    matches.append({"stage": "GF", "a": a, "b": b, "bo": 5,
                     "winner": r["winner"], "score": r["score"],
                     "maps": r["maps"]})
    collect(r)
    champion = r["winner"]; runner_up = r["loser"]

    sf_losers = [p for p in sum(sf_pairs, ()) if p not in sf_winners]
    qf_losers = [p for p in sum(qf_pairs, ()) if p not in qf_winners]

    return {"champion": champion, "runner_up": runner_up,
             "top4": sf_winners, "top8": seeded,
             "qf_losers": qf_losers, "sf_losers": sf_losers,
             "matches": matches,
             "player_ratings": dict(player_ratings)}
