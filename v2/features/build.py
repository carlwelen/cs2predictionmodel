"""
Feature extractor.

Given two teams + a date + a map (optional), produce the feature vector
used by the match-outcome model. Snapshot ratings are read from the
trained state, NOT recomputed — call this only after `trainer.train`.

Feature list (~25 cols, all numeric):
  0  glicko_global_diff       (a.mu - b.mu)
  1  glicko_global_phi_sum    (a.phi + b.phi)         # uncertainty
  2  glicko_global_E          (closed-form Glicko exp score for a)
  3  glicko_map_diff          (per-map mu_a - mu_b) or 0 if unknown
  4  glicko_map_E             (per-map exp score for a) or 0.5
  5  openskill_diff           (sum mu_a - sum mu_b, public scale)
  6  openskill_var            (sum sigma^2 across both teams)
  7  openskill_E              (Plackett-Luce P(a wins))
  8  vrs_diff                 (a_points - b_points; 0 if unknown)
  9  vrs_a_rank               (negative, so higher is better)
 10  vrs_b_rank
 11  form_global_a            (EWMA win-rate)
 12  form_global_b
 13  form_global_n_a          (decayed match count, log1p)
 14  form_global_n_b
 15  form_map_a               (per-map EWMA win-rate)
 16  form_map_b
 17  h2h_a_minus_b            (recent H2H delta)
 18  lan_flag
 19  roster_changed_a         (1 if any player change in last 30d)
 20  roster_changed_b
 21  market_p_a               (Polymarket implied prob, or 0.5 if N/A)
 22  market_present           (1 if market data was available)
 23  intercept                (always 1.0)
"""
from __future__ import annotations
import math
from datetime import datetime, timedelta


FEATURE_NAMES = [
    "glicko_global_diff",
    "glicko_global_phi_sum",
    "glicko_global_E",
    "glicko_map_diff",
    "glicko_map_E",
    "openskill_diff",
    "openskill_var",
    "openskill_E",
    "vrs_diff",
    "vrs_a_rank",
    "vrs_b_rank",
    "form_global_a",
    "form_global_b",
    "form_global_n_a",
    "form_global_n_b",
    "form_map_a",
    "form_map_b",
    "h2h_a_minus_b",
    "lan_flag",
    "roster_changed_a",
    "roster_changed_b",
    "market_p_a",
    "market_present",
    "intercept",
]


def _logistic(x):
    if x > 50: return 1.0
    if x < -50: return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def build(state, conn, team_a: str, team_b: str, *,
          map_name: str | None = None,
          at: datetime | None = None,
          lan: bool = True,
          market_p_a: float | None = None) -> list[float]:
    at = at or datetime.utcnow()

    gl_g = state["glicko_global"]
    a_g = gl_g.get(team_a)
    b_g = gl_g.get(team_b)
    glicko_E = gl_g.expected(team_a, team_b)

    # Per-map glicko
    glicko_map_diff = 0.0
    glicko_map_E = 0.5
    if map_name and map_name in state["glicko_map"]:
        gm = state["glicko_map"][map_name]
        glicko_map_diff = gm.get(team_a).mu - gm.get(team_b).mu
        glicko_map_E = gm.expected(team_a, team_b)

    # OpenSkill — get rosters from DB (most recent)
    roster_a = _current_roster(conn, team_a)
    roster_b = _current_roster(conn, team_b)
    os_engine = state["openskill"]
    if roster_a and roster_b:
        mu_a, var_a = os_engine.team_rating(roster_a)
        mu_b, var_b = os_engine.team_rating(roster_b)
        os_diff = mu_a - mu_b
        os_var = var_a + var_b
        os_E = os_engine.predict(roster_a, roster_b)
    else:
        os_diff = os_var = 0.0
        os_E = 0.5

    # VRS
    vrs_diff = 0.0
    vrs_a_rank = vrs_b_rank = 0.0
    row = conn.execute("""
        SELECT v.team_id, v.points, v.rank, t.name FROM vrs_history v
        JOIN teams t ON t.team_id = v.team_id
        WHERE t.name IN (?, ?)
          AND v.snapshot_date = (SELECT MAX(snapshot_date) FROM vrs_history)
    """, (team_a, team_b)).fetchall()
    vrs_by_team = {r["name"]: (r["points"], r["rank"]) for r in row}
    if team_a in vrs_by_team and team_b in vrs_by_team:
        pa, ra = vrs_by_team[team_a]
        pb, rb = vrs_by_team[team_b]
        vrs_diff = (pa or 0) - (pb or 0)
        vrs_a_rank = -(ra or 100) / 100.0    # negative so higher is better
        vrs_b_rank = -(rb or 100) / 100.0

    # Form
    form = state["form"]
    fa, na = form.global_form(team_a, at)
    fb, nb = form.global_form(team_b, at)
    if map_name:
        fma, _ = form.map_form(team_a, map_name, at)
        fmb, _ = form.map_form(team_b, map_name, at)
    else:
        fma = fmb = 0.5

    # H2H
    h2h_w, h2h_l = form.h2h(team_a, team_b, since=at - timedelta(days=180))
    h2h_diff = (h2h_w - h2h_l) / max(1, h2h_w + h2h_l + 1)

    # Roster changes
    rc_a = _roster_changed_recently(conn, team_a, at)
    rc_b = _roster_changed_recently(conn, team_b, at)

    # Market prior
    mp = 0.5 if market_p_a is None else float(market_p_a)
    market_present = 0.0 if market_p_a is None else 1.0

    return [
        (a_g.mu - b_g.mu) / 100.0,    # scale for numerical stability
        (a_g.phi + b_g.phi) / 100.0,
        glicko_E,
        glicko_map_diff / 100.0,
        glicko_map_E,
        os_diff / 5.0,
        os_var / 100.0,
        os_E,
        vrs_diff / 100.0,
        vrs_a_rank,
        vrs_b_rank,
        fa,
        fb,
        math.log1p(na),
        math.log1p(nb),
        fma,
        fmb,
        h2h_diff,
        1.0 if lan else 0.0,
        1.0 if rc_a else 0.0,
        1.0 if rc_b else 0.0,
        mp,
        market_present,
        1.0,
    ]


def _current_roster(conn, team_name: str) -> list[str]:
    """Most-recent 5 players attached to team_name."""
    rows = conn.execute("""
        SELECT p.handle FROM roster r
        JOIN players p ON p.player_id = r.player_id
        JOIN teams t ON t.team_id = r.team_id
        WHERE t.name = ?
        ORDER BY r.start_date DESC LIMIT 5
    """, (team_name,)).fetchall()
    return [r["handle"] for r in rows]


def _roster_changed_recently(conn, team_name: str,
                              at: datetime,
                              days: int = 30) -> bool:
    cutoff = (at.date()).isoformat()
    start = (at - timedelta(days=days)).date().isoformat()
    row = conn.execute("""
        SELECT COUNT(*) c FROM roster r
        JOIN teams t ON t.team_id = r.team_id
        WHERE t.name = ?
          AND r.start_date BETWEEN ? AND ?
    """, (team_name, start, cutoff)).fetchone()
    return (row["c"] or 0) > 0
