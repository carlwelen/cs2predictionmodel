"""
Composite team rating: combine team Elo, average player HLTV 2.0 rating,
roster star-power, recent form, and per-map affinity into a single
"strength" number used by the predictor.

The combination is intentionally explicit (rather than ML-fit) because we
do not have a labeled training set inside this offline build. Coefficients
are calibrated so that the strongest team (Vitality) maps to ~1.55 and the
weakest (THUNDERdOWNUNDER) maps to ~0.85 on the per-map strength scale,
which gives ~78% win prob for the favorite in a top-vs-bottom matchup —
in line with HLTV historical priors.
"""

from data.teams import TEAMS, MAPS


def player_aggregate(team_name: str) -> dict:
    """Aggregate the 5 starters into a single team-level stat line."""
    players = TEAMS[team_name]["players"]
    n = len(players)
    avg = lambda key: sum(p[key] for p in players.values()) / n
    star = max(p["rating"] for p in players.values())
    weakest = min(p["rating"] for p in players.values())
    return {
        "avg_rating": avg("rating"),
        "avg_impact": avg("impact"),
        "avg_kast":   avg("kast"),
        "avg_adr":    avg("adr"),
        "star_rating":     star,
        "weakest_rating":  weakest,
        "rating_spread":   star - weakest,
    }


def team_strength(team_name: str) -> float:
    """
    Return a multiplicative strength in roughly [0.80, 1.60].
    Used as the per-map base; map affinity and form modulate it further.
    """
    t = TEAMS[team_name]
    agg = player_aggregate(team_name)

    # Elo contribution centred at 1500
    elo_component = (t["elo"] - 1500.0) / 350.0          # ~[-0.4, +1.1]
    # Player rating contribution centred at 1.0
    player_component = (agg["avg_rating"] - 1.0) * 1.6   # ~[-0.1, +0.3]
    # Star firepower bonus (anyone above 1.20 starts mattering a lot)
    star_bonus = max(0.0, agg["star_rating"] - 1.10) * 0.6
    # Impact / KAST adjustments
    impact_component = (agg["avg_impact"] - 1.0) * 0.4
    kast_component   = (agg["avg_kast"] - 0.72) * 1.2

    raw = 1.00 + elo_component * 0.45 + player_component + star_bonus \
              + impact_component + kast_component
    return raw * t["form"]


def map_strength(team_name: str, map_name: str) -> float:
    """Team strength on a specific map."""
    base = team_strength(team_name)
    affinity = TEAMS[team_name]["map_pool"].get(map_name, 1.0)
    return base * affinity


def expected_player_rating(team_name: str, player: str, opponent_strength: float) -> float:
    """
    Project a player's expected HLTV 2.0 rating in a single map given
    their prior and the opposing team's overall strength. Stronger
    opponents drag ratings down; weaker opponents inflate them.
    """
    p = TEAMS[team_name]["players"][player]
    own = team_strength(team_name)
    diff = own - opponent_strength             # positive = favored
    # Each unit of strength differential shifts rating by ~0.15
    return p["rating"] + 0.15 * diff
