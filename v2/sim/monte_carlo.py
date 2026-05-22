"""
Run N IEM Cologne Major 2026 simulations and aggregate to pickems.
"""
from __future__ import annotations
import pickle
import random
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from .event import (STAGE1_INVITES, STAGE2_INVITES, STAGE3_INVITES,
                     STAGE1_OPENING, EVENT_START, canonical_name)
from .swiss import simulate_swiss
from .playoffs import simulate_playoffs


def _seed_playoffs(records, buchholz, advanced):
    def key(t):
        w, l = records[t]
        return (-w, -buchholz.get(t, 0))
    return sorted(advanced, key=key)


def run_one_tournament(state, conn, *,
                        rng: random.Random,
                        at: datetime,
                        market_priors: dict | None = None) -> dict:
    s1 = list(STAGE1_INVITES)
    r1 = simulate_swiss(state, conn, s1, all_bo3=False, rng=rng,
                          at=at, market_priors=market_priors)
    s2_field = r1["advanced"] + list(STAGE2_INVITES)

    r2 = simulate_swiss(state, conn, s2_field, all_bo3=False, rng=rng,
                          at=at, market_priors=market_priors)
    s3_field = r2["advanced"] + list(STAGE3_INVITES)

    r3 = simulate_swiss(state, conn, s3_field, all_bo3=True, rng=rng,
                          at=at, market_priors=market_priors)

    records = r3["records"]
    buchholz = defaultdict(int)
    played = defaultdict(set)
    for m in r3["matches"]:
        played[m["a"]].add(m["b"]); played[m["b"]].add(m["a"])
    for t in s3_field:
        buchholz[t] = sum(records[o][0] for o in played[t])
    seeded = _seed_playoffs(records, buchholz, r3["advanced"])
    if len(seeded) != 8:
        seeded = (seeded + r3["eliminated"])[:8]
    rp = simulate_playoffs(state, conn, seeded, rng=rng,
                             at=at, market_priors=market_priors)

    all_ratings = defaultdict(list)
    for src in (r1["player_ratings"], r2["player_ratings"],
                 r3["player_ratings"], rp["player_ratings"]):
        for p, vs in src.items():
            all_ratings[p].extend(vs)
    return {"stage1": r1, "stage2": r2, "stage3": r3, "playoffs": rp,
             "player_ratings": dict(all_ratings),
             "playoff_seeds": seeded}


def run_many(artifacts_path: Path, conn, *,
              n_sims: int = 5000, seed: int = 42,
              market_priors: dict | None = None,
              at: datetime | None = None) -> dict:
    with open(artifacts_path, "rb") as fh:
        state = pickle.load(fh)
    at = at or datetime.combine(EVENT_START, datetime.min.time())
    rng = random.Random(seed)

    p_adv_s1 = Counter()
    p_adv_s2 = Counter()
    p_playoffs = Counter()
    p_top4 = Counter()
    p_top2 = Counter()
    p_champ = Counter()
    finish_dist = defaultdict(Counter)
    player_avg = defaultdict(list)
    mvp_counter = Counter()

    for i in range(n_sims):
        t = run_one_tournament(state, conn, rng=rng, at=at,
                                 market_priors=market_priors)
        for team in t["stage1"]["advanced"]:
            p_adv_s1[team] += 1
        for team in t["stage2"]["advanced"]:
            p_adv_s2[team] += 1
        for team in t["playoff_seeds"]:
            p_playoffs[team] += 1
        for team in t["playoffs"]["top4"]:
            p_top4[team] += 1
        p_top2[t["playoffs"]["champion"]] += 1
        p_top2[t["playoffs"]["runner_up"]] += 1
        p_champ[t["playoffs"]["champion"]] += 1

        finish_dist[t["playoffs"]["champion"]]["1st"] += 1
        finish_dist[t["playoffs"]["runner_up"]]["2nd"] += 1
        for team in t["playoffs"]["sf_losers"]:
            finish_dist[team]["3-4"] += 1
        for team in t["playoffs"]["qf_losers"]:
            finish_dist[team]["5-8"] += 1

        sim_avgs = {}
        for p, vs in t["player_ratings"].items():
            avg = sum(vs) / len(vs)
            player_avg[p].append(avg)
            sim_avgs[p] = avg
        playoff_players = set()
        for team in t["playoff_seeds"]:
            for r in conn.execute(
                "SELECT p.handle FROM roster r JOIN players p ON p.player_id=r.player_id "
                "JOIN teams t ON t.team_id=r.team_id WHERE t.name = ? "
                "ORDER BY r.start_date DESC LIMIT 5", (team,)):
                playoff_players.add(r["handle"])
        eligible = {p: r for p, r in sim_avgs.items() if p in playoff_players}
        if eligible:
            mvp_counter[max(eligible, key=eligible.get)] += 1

    def pct(c):
        return {t: round(100 * v / n_sims, 1) for t, v in c.items()}

    return {
        "n_sims": n_sims,
        "p_advance_s1": pct(p_adv_s1),
        "p_advance_s2": pct(p_adv_s2),
        "p_make_playoffs": pct(p_playoffs),
        "p_top4": pct(p_top4),
        "p_top2": pct(p_top2),
        "p_champion": pct(p_champ),
        "finish_distribution": {t: dict(d) for t, d in finish_dist.items()},
        "player_avg_rating": {p: round(sum(v)/len(v), 3)
                                for p, v in player_avg.items()},
        "mvp_share": pct(mvp_counter),
    }
