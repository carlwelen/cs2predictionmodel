"""
Single-elim 8-team playoff bracket. Bo3 throughout, Bo5 grand final.

Seeding: top finisher in Stage 3 (by wins, then Buchholz) is seed 1.
Standard cross-bracket: 1v8, 4v5 | 2v7, 3v6.
"""

import random
from collections import defaultdict
from model.predict import simulate_series


def simulate_playoffs(seeded_teams: list[str], rng: random.Random) -> dict:
    """
    seeded_teams[0] is the #1 seed. Must contain exactly 8 names.
    """
    assert len(seeded_teams) == 8
    s = seeded_teams
    qf_pairings = [
        (s[0], s[7]),   # 1 v 8
        (s[3], s[4]),   # 4 v 5
        (s[1], s[6]),   # 2 v 7
        (s[2], s[5]),   # 3 v 6
    ]
    player_ratings = defaultdict(list)
    matches = []

    def collect(result):
        for p, r in result["player_ratings"].items():
            player_ratings[p].append(r)

    # Quarter-finals (Bo3)
    qf_results = []
    for a, b in qf_pairings:
        r = simulate_series(a, b, 3, rng)
        matches.append({"stage": "QF", "a": a, "b": b, "bo": 3,
                        "winner": r["winner"], "score": r["score"], "maps": r["maps"]})
        qf_results.append(r["winner"])
        collect(r)

    # Semi-finals (Bo3): QF1 winner vs QF2 winner, QF3 winner vs QF4 winner
    sf_pairings = [(qf_results[0], qf_results[1]),
                   (qf_results[2], qf_results[3])]
    sf_results = []
    for a, b in sf_pairings:
        r = simulate_series(a, b, 3, rng)
        matches.append({"stage": "SF", "a": a, "b": b, "bo": 3,
                        "winner": r["winner"], "score": r["score"], "maps": r["maps"]})
        sf_results.append(r["winner"])
        collect(r)

    # Grand final (Bo5)
    a, b = sf_results
    r = simulate_series(a, b, 5, rng)
    matches.append({"stage": "GF", "a": a, "b": b, "bo": 5,
                    "winner": r["winner"], "score": r["score"], "maps": r["maps"]})
    collect(r)
    champion = r["winner"]
    runner_up = r["loser"]

    # Semis losers tied for 3rd-4th
    sf_losers = [p for p in sum(sf_pairings, ()) if p not in sf_results]
    qf_losers = [p for p in sum(qf_pairings, ()) if p not in qf_results]

    return {
        "champion": champion,
        "runner_up": runner_up,
        "top4": sf_results,
        "top8": seeded_teams,
        "qf_losers": qf_losers,
        "sf_losers": sf_losers,
        "matches": matches,
        "player_ratings": dict(player_ratings),
    }
