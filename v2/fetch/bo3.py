"""
bo3.gg API client.

API root: https://bo3.gg/api/v1
Public, no auth. per_page is hardcoded to 10 — pagination is the
bottleneck. We respect ~1 req/sec.

Endpoints used:
  /matches              — list of matches (paginate by ?page=N)
  /games?match_id=X     — per-map data for one match
  /teams                — team_id → name mapping (paginate)
"""
from __future__ import annotations
import sys
import time
import urllib.parse
from datetime import datetime, date
from .http import get_json
from ..db import upsert_team

API = "https://bo3.gg/api/v1"

# CS2 launched 2023-09-27. Anything before that is CS:GO — different
# meta, different maps. We can still ingest for player-level priors
# but mark them as CSGO.
CS2_START = date(2023, 9, 27)


def list_teams(max_pages: int = 50) -> list[dict]:
    """Iterate /teams. Returns combined list."""
    out = []
    for page in range(1, max_pages + 1):
        url = f"{API}/teams?page={page}&sort=-rank"
        try:
            r = get_json(url, cache_ttl=7 * 86400)
        except Exception:
            break
        for t in r["results"]:
            out.append(t)
        if page >= r["total"]["pages"]:
            break
        time.sleep(1.0)
    return out


PAGE_LIMIT = 100   # API max


def fetch_matches_page(offset: int = 0, limit: int = PAGE_LIMIT,
                       sort: str = "-end_date") -> dict:
    """JSON:API-style pagination via page[offset] + page[limit]."""
    url = (f"{API}/matches"
           f"?page%5Boffset%5D={offset}"
           f"&page%5Blimit%5D={limit}"
           f"&sort={sort}"
           f"&with=teams")
    return get_json(url, cache_ttl=24 * 3600)


def fetch_games_for_match(match_id: int) -> list[dict]:
    url = f"{API}/games?match_id={match_id}"
    try:
        r = get_json(url, cache_ttl=30 * 86400)
        return r.get("results", [])
    except Exception:
        return []


def is_useful(m: dict, *, accept_tiers: set[str], min_date: date) -> bool:
    """Filter rule: tier in set, has scores, date >= min_date."""
    if m.get("tier") not in accept_tiers:
        return False
    if m.get("team1_score") is None or m.get("team2_score") is None:
        return False
    if not m.get("winner_team_id"):
        return False
    ed = m.get("end_date") or m.get("start_date")
    if not ed:
        return False
    d = datetime.fromisoformat(ed.replace("Z", "+00:00")).date()
    return d >= min_date


def ingest_team_directory(conn, *, max_pages: int = 50,
                          progress: bool = True) -> int:
    """Pull bo3 teams into the `teams` table.

    We store bo3's team_id in hltv_id column as a stand-in foreign key,
    since that's the cross-reference we have. (Renaming the column would
    be cleaner but breaks compat.)
    """
    teams = list_teams(max_pages=max_pages)
    n = 0
    for t in teams:
        name = t.get("name") or t.get("slug")
        if not name:
            continue
        # Use bo3 ID as primary cross-ref
        team_id = upsert_team(conn, name, hltv_id=t.get("id"))
        n += 1
    conn.commit()
    return n


def _upsert_team_from_obj(conn, t: dict) -> int | None:
    """Upsert from a bo3 team object embedded in a match payload."""
    if not t:
        return None
    name = t.get("name") or t.get("slug")
    if not name:
        return None
    return upsert_team(conn, name, hltv_id=t.get("id"))


def ingest_matches(conn, *,
                   accept_tiers: set[str] = None,
                   min_date: date = CS2_START,
                   max_pages: int = 1500,
                   pull_maps: bool = True,
                   progress: bool = True) -> dict:
    """Walk paginated /matches descending by end_date until min_date,
    persist to `matches` and (optionally) `maps_played`."""
    accept_tiers = accept_tiers or {"s", "a", "b"}
    n_matches = 0
    n_maps = 0
    n_skipped = 0
    last_date = None
    bo3_to_team = {}   # cache within this run

    for page in range(1, max_pages + 1):
        offset = (page - 1) * PAGE_LIMIT
        try:
            r = fetch_matches_page(offset=offset, limit=PAGE_LIMIT)
        except Exception as e:
            print(f"  page {page} (offset={offset}) failed: {e}",
                  file=sys.stderr)
            break
        for m in r["results"]:
            ed = m.get("end_date") or m.get("start_date") or ""
            if ed:
                last_date = ed[:10]
            if not is_useful(m, accept_tiers=accept_tiers, min_date=min_date):
                n_skipped += 1
                continue

            # Use embedded team objects to upsert
            t1_obj = m.get("team1") or {}
            t2_obj = m.get("team2") or {}
            t1 = bo3_to_team.get(m["team1_id"]) \
                or _upsert_team_from_obj(conn, t1_obj)
            t2 = bo3_to_team.get(m["team2_id"]) \
                or _upsert_team_from_obj(conn, t2_obj)
            if not (t1 and t2):
                n_skipped += 1
                continue
            bo3_to_team[m["team1_id"]] = t1
            bo3_to_team[m["team2_id"]] = t2
            winner = (t1 if m.get("winner_team_id") == m["team1_id"]
                      else t2 if m.get("winner_team_id") == m["team2_id"]
                      else None)
            conn.execute(
                "INSERT OR REPLACE INTO matches "
                "(match_id, event_id, date, team_a, team_b, bo, "
                " winner, score_a, score_b, lan, source) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (m["id"], m.get("tournament_id"),
                 m["end_date"] or m["start_date"],
                 t1, t2, m.get("bo_type") or 1, winner,
                 m["team1_score"], m["team2_score"],
                 None, "bo3.gg"))
            n_matches += 1
            if pull_maps:
                # Use bo3.gg's maps_score boolean array to compute per-map
                # winners without an extra request per match. This is a
                # huge speedup vs hitting /games for every match.
                ms = m.get("maps_score") or []
                # We don't get map_name from listing — leave NULL and
                # fill in later via /games for a sample if needed.
                for idx, t1_won in enumerate(ms, start=1):
                    map_winner = t1 if t1_won else t2
                    conn.execute(
                        "INSERT OR REPLACE INTO maps_played "
                        "(match_id, map_order, map_name, winner, "
                        " score_a, score_b, t_rounds_a, ct_rounds_a, "
                        " t_rounds_b, ct_rounds_b) "
                        "VALUES (?, ?, NULL, ?, NULL, NULL, "
                        " NULL, NULL, NULL, NULL)",
                        (m["id"], idx, map_winner))
                    n_maps += 1
        conn.commit()
        if progress and page % 5 == 0:
            print(f"  page {page} (offset={offset+PAGE_LIMIT}): "
                  f"kept={n_matches} maps={n_maps} "
                  f"skipped={n_skipped} last_date={last_date}",
                  file=sys.stderr)
        if last_date and last_date < min_date.isoformat():
            break
        # total.pages assumes the API's default per_page=10, so it overstates
        # how many of *our* 100-limit pages exist. Use total.count instead.
        total_count = r.get("total", {}).get("count", 0)
        if offset + PAGE_LIMIT >= total_count:
            break
        time.sleep(0.5)
    return {"matches": n_matches, "maps": n_maps,
            "skipped": n_skipped, "pages_walked": page,
            "last_date_seen": last_date}


def enrich_with_map_names(conn, *, max_matches: int = 1000,
                          progress: bool = True) -> int:
    """For matches that have maps_played rows with NULL map_name, hit
    /api/v1/games to fill them in. Hits are cached so safe to re-run."""
    rows = conn.execute("""
        SELECT DISTINCT m.match_id, m.date
        FROM matches m
        JOIN maps_played mp ON mp.match_id = m.match_id
        WHERE mp.map_name IS NULL
        ORDER BY m.date DESC
        LIMIT ?
    """, (max_matches,)).fetchall()
    n = 0
    for r in rows:
        games = fetch_games_for_match(r["match_id"])
        for g in games:
            mapname = (g.get("map_name") or "").replace("de_", "").title()
            if not mapname:
                continue
            order = g.get("number") or 1
            ws = g.get("winner_clan_score")
            ls = g.get("loser_clan_score")
            conn.execute(
                "UPDATE maps_played SET map_name = ?, "
                "score_a = COALESCE(score_a, ?), "
                "score_b = COALESCE(score_b, ?) "
                "WHERE match_id = ? AND map_order = ?",
                (mapname, ws, ls, r["match_id"], order))
            n += 1
        conn.commit()
        if progress and n and n % 100 == 0:
            print(f"  enriched {n} maps so far...", file=sys.stderr)
        time.sleep(0.5)
    return n
