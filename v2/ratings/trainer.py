"""
Train all rating systems by walking matches chronologically.

For each match in time order:
  1. Snapshot pre-match ratings (used as features)
  2. Apply Glicko-2 update (global + per-map)
  3. Apply OpenSkill update (player-level)
  4. Update form tracker
"""
from __future__ import annotations
import sqlite3
from datetime import datetime
from collections import defaultdict
from .glicko2 import Glicko2
from .openskill import OpenSkill
from .form import FormTracker


def _parse_date(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)


def _roster_at(conn, team_id: int, when: datetime) -> list[str]:
    """Best-effort: return up to 5 player handles attached to this team
    on or before `when`. Falls back to the most recent roster ever."""
    rows = conn.execute("""
        SELECT p.handle, r.start_date
        FROM roster r JOIN players p ON p.player_id = r.player_id
        WHERE r.team_id = ? AND r.start_date <= ?
          AND (r.end_date IS NULL OR r.end_date >= ?)
        ORDER BY r.start_date DESC LIMIT 5
    """, (team_id, when.date().isoformat(), when.date().isoformat())).fetchall()
    if rows:
        return [r["handle"] for r in rows]
    # Fallback: most recent roster
    rows = conn.execute("""
        SELECT p.handle FROM roster r JOIN players p ON p.player_id = r.player_id
        WHERE r.team_id = ? ORDER BY r.start_date DESC LIMIT 5
    """, (team_id,)).fetchall()
    return [r["handle"] for r in rows]


def train(conn: sqlite3.Connection, *,
          progress: bool = True) -> dict:
    """
    Walk all complete matches in chronological order, updating ratings.
    Returns the final {glicko_global, glicko_map[m], openskill, form}
    state objects.
    """
    gl_global = Glicko2()
    gl_map = defaultdict(Glicko2)  # one Glicko per map
    os_engine = OpenSkill()
    form = FormTracker()

    cursor = conn.execute("""
        SELECT m.match_id, m.date, m.team_a, m.team_b,
               m.winner, m.score_a, m.score_b, m.bo, m.lan,
               t1.name AS name_a, t2.name AS name_b
        FROM matches m
        JOIN teams t1 ON t1.team_id = m.team_a
        JOIN teams t2 ON t2.team_id = m.team_b
        WHERE m.winner IS NOT NULL
        ORDER BY m.date ASC
    """)
    n = 0
    n_map_rows = 0
    for r in cursor:
        try:
            when = _parse_date(r["date"])
        except Exception:
            continue
        a, b = r["name_a"], r["name_b"]
        a_won = (r["winner"] == r["team_a"])

        # Maps for this match (may be empty if pull_maps was skipped)
        maps = conn.execute("""
            SELECT map_name, winner FROM maps_played
            WHERE match_id = ? AND winner IS NOT NULL
            ORDER BY map_order
        """, (r["match_id"],)).fetchall()

        # Apply Glicko-2 global update: 1 game per match in this period
        # We do per-match periods which is the simplest valid Glicko-2 usage;
        # update_period requires building game dicts.
        gl_global.update_period({
            a: [(b, 1.0 if a_won else 0.0)],
            b: [(a, 1.0 if not a_won else 0.0)],
        })

        # Per-map updates: only if map_name present
        for mp in maps:
            mn = mp["map_name"]
            if not mn:
                continue
            m_a_won = (mp["winner"] == r["team_a"])
            gl_map[mn].update_period({
                a: [(b, 1.0 if m_a_won else 0.0)],
                b: [(a, 1.0 if not m_a_won else 0.0)],
            })
            n_map_rows += 1

        # Form
        is_lan = bool(r["lan"]) if r["lan"] is not None else True
        form.record(a, b, a_won, when, lan=is_lan)
        form.record(b, a, not a_won, when, lan=is_lan)
        for mp in maps:
            mn = mp["map_name"]
            if not mn:
                continue
            m_a_won = (mp["winner"] == r["team_a"])
            form.record(a, b, m_a_won, when, map_name=mn, lan=is_lan)
            form.record(b, a, not m_a_won, when, map_name=mn, lan=is_lan)

        # OpenSkill: skip if we don't have rosters for both teams
        roster_a = _roster_at(conn, r["team_a"], when)
        roster_b = _roster_at(conn, r["team_b"], when)
        if len(roster_a) >= 3 and len(roster_b) >= 3:
            os_engine.update(roster_a, roster_b, a_won)

        n += 1
        if progress and n % 1000 == 0:
            print(f"  trained on {n} matches, {n_map_rows} map rows, "
                  f"openskill={len(os_engine.players)} players")
    return {
        "glicko_global": gl_global,
        "glicko_map": dict(gl_map),
        "openskill": os_engine,
        "form": form,
        "n_matches_trained": n,
        "n_map_rows": n_map_rows,
    }
