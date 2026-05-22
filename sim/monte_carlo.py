"""
Run N full tournament simulations and aggregate the results into pickems.
"""

import random
from collections import defaultdict, Counter
from data.teams import TEAMS, stage_pool
from sim.swiss import simulate_swiss
from sim.playoffs import simulate_playoffs


def _seed_playoffs(stage3_records, stage3_buchholz, advanced):
    """Seed top-8 by (wins desc, buchholz desc, prior elo desc)."""
    def key(t):
        w, l = stage3_records[t]
        return (-w, -stage3_buchholz.get(t, 0), -TEAMS[t]["elo"])
    return sorted(advanced, key=key)


def run_one_tournament(rng: random.Random) -> dict:
    s1 = stage_pool("S1")
    s2_invites = stage_pool("S2")
    s3_invites = stage_pool("S3")

    # ----- Stage 1 -----
    r1 = simulate_swiss(s1, all_bo3=False, rng=rng)
    s2_field = r1["advanced"] + s2_invites

    # ----- Stage 2 -----
    r2 = simulate_swiss(s2_field, all_bo3=False, rng=rng)
    s3_field = r2["advanced"] + s3_invites

    # ----- Stage 3 -----
    r3 = simulate_swiss(s3_field, all_bo3=True, rng=rng)

    # Build per-team records & buchholz from stage 3 for seeding
    stage3_records = r3["records"]
    stage3_buchholz = defaultdict(int)
    played = defaultdict(set)
    for m in r3["matches"]:
        played[m["a"]].add(m["b"])
        played[m["b"]].add(m["a"])
    for t in s3_field:
        stage3_buchholz[t] = sum(stage3_records[o][0] for o in played[t])

    seeded = _seed_playoffs(stage3_records, stage3_buchholz, r3["advanced"])
    if len(seeded) != 8:
        # Shouldn't happen but guard anyway
        seeded = (seeded + r3["eliminated"])[:8]

    rp = simulate_playoffs(seeded, rng)

    # Merge player ratings
    all_ratings = defaultdict(list)
    for src in (r1["player_ratings"], r2["player_ratings"],
                r3["player_ratings"], rp["player_ratings"]):
        for p, vs in src.items():
            all_ratings[p].extend(vs)

    return {
        "stage1": r1, "stage2": r2, "stage3": r3, "playoffs": rp,
        "player_ratings": dict(all_ratings),
        "playoff_seeds": seeded,
    }


def run_many(n_sims: int, seed: int = 42) -> dict:
    """Aggregate `n_sims` tournaments into probabilistic pickems."""
    rng = random.Random(seed)

    p_advance_s1 = Counter()        # made it out of Stage 1
    p_advance_s2 = Counter()        # reached Stage 3
    p_make_playoffs = Counter()     # top 8 of Stage 3
    p_top4 = Counter()
    p_top2 = Counter()
    p_champion = Counter()
    finish_distribution = defaultdict(Counter)   # team -> {"champion": k, ...}

    player_rating_acc = defaultdict(list)
    mvp_counter = Counter()

    for i in range(n_sims):
        t = run_one_tournament(rng)

        for team in t["stage1"]["advanced"]:
            p_advance_s1[team] += 1
        for team in t["stage2"]["advanced"]:
            p_advance_s2[team] += 1
        for team in t["playoff_seeds"]:
            p_make_playoffs[team] += 1
        for team in t["playoffs"]["top4"]:
            p_top4[team] += 1
        p_top2[t["playoffs"]["champion"]] += 1
        p_top2[t["playoffs"]["runner_up"]] += 1
        p_champion[t["playoffs"]["champion"]] += 1

        # Finishing position bucket
        finish_distribution[t["playoffs"]["champion"]]["1st"] += 1
        finish_distribution[t["playoffs"]["runner_up"]]["2nd"] += 1
        for team in t["playoffs"]["sf_losers"]:
            finish_distribution[team]["3-4"] += 1
        for team in t["playoffs"]["qf_losers"]:
            finish_distribution[team]["5-8"] += 1

        # Player ratings across the run
        sim_avgs = {}
        for p, vs in t["player_ratings"].items():
            avg = sum(vs) / len(vs)
            player_rating_acc[p].append(avg)
            sim_avgs[p] = avg

        # MVP for this sim: best avg rating among playoff participants
        playoff_players = set()
        for team in t["playoff_seeds"]:
            playoff_players.update(TEAMS[team]["players"].keys())
        eligible = {p: r for p, r in sim_avgs.items() if p in playoff_players}
        if eligible:
            mvp = max(eligible, key=eligible.get)
            mvp_counter[mvp] += 1

    def to_pct(counter):
        return {team: round(100.0 * c / n_sims, 1) for team, c in counter.items()}

    player_avg = {p: round(sum(v) / len(v), 3) for p, v in player_rating_acc.items()}

    return {
        "n_sims": n_sims,
        "p_advance_s1": to_pct(p_advance_s1),
        "p_advance_s2": to_pct(p_advance_s2),
        "p_make_playoffs": to_pct(p_make_playoffs),
        "p_top4": to_pct(p_top4),
        "p_top2": to_pct(p_top2),
        "p_champion": to_pct(p_champion),
        "finish_distribution": {t: dict(d) for t, d in finish_distribution.items()},
        "player_avg_rating": player_avg,
        "mvp_share": to_pct(mvp_counter),
    }
