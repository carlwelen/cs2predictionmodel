"""
Valve Regional Standings ingestion.

Source repo layout (verified 2026-05-22):
  live/<YYYY>/standings_global_<YYYY_MM_DD>.md
  live/<YYYY>/standings_<region>_<YYYY_MM_DD>.md
  live/<YYYY>/details/<YYYY_MM_DD>/<rank>--<team_slug>--<p1>-<p2>-<p3>-<p4>-<p5>.md

The details filenames are the *canonical Valve view* of each team's
current roster — much better than any scraped source.
"""
from __future__ import annotations
import re
from datetime import date
from .http import get, get_json
from ..db import upsert_team, upsert_player

GH_API = "https://api.github.com/repos/ValveSoftware/counter-strike_regional_standings/contents"
GH_RAW = "https://raw.githubusercontent.com/ValveSoftware/counter-strike_regional_standings/main"


def _list_year(year: int) -> list[dict]:
    return get_json(f"{GH_API}/live/{year}", cache_ttl=3600)


def list_snapshots(years: list[int] = None) -> list[date]:
    """Return all standings_global_*.md snapshot dates."""
    years = years or [2024, 2025, 2026]
    snaps = []
    for y in years:
        try:
            files = _list_year(y)
        except Exception:
            continue
        for f in files:
            if f["type"] != "file":
                continue
            m = re.match(r"standings_global_(\d{4})_(\d{2})_(\d{2})\.md",
                         f["name"])
            if m:
                snaps.append(date(int(m.group(1)),
                                  int(m.group(2)),
                                  int(m.group(3))))
    return sorted(snaps)


# Global standings rows (verified 2026-05-04 format):
#   | 1        |   2081 | Vitality      | apEX, flameZ, mezii, ropz, ZywOo | [details](...) |
ROW_RE = re.compile(
    r"^\|\s*(\d+)\s*"          # standing
    r"\|\s*([\d\.]+)\s*"       # points
    r"\|\s*([^|]+?)\s*"        # team name
    r"\|\s*([^|]+?)\s*"        # roster (comma-separated handles)
    r"\|",
    re.MULTILINE,
)


def parse_global_md(md: str) -> list[dict]:
    out = []
    for m in ROW_RE.finditer(md):
        try:
            rank = int(m.group(1))
            points = float(m.group(2))
        except (ValueError, AttributeError):
            continue
        team = m.group(3).strip()
        roster_blob = m.group(4).strip()
        # Skip header / separator rows
        if team.lower() in {"team name", "team", ""} or "---" in team:
            continue
        if "---" in roster_blob:
            continue
        # Players are comma-separated; strip whitespace
        players = [p.strip() for p in roster_blob.split(",") if p.strip()]
        out.append({"rank": rank, "team": team,
                    "region": None, "points": points,
                    "players": players})
    return out


# details filename: 0001--vitality--apex-flamez-mezii-ropz-zywoo.md
DETAILS_RE = re.compile(
    r"^(\d{4})--([^-]+(?:_[^-]+)*)--([a-z0-9_-]+)\.md$"
)

# A "player slug" sometimes has a dash inside (e.g. "slaxz-"); the file
# joins five player slugs with single dashes, which makes parsing
# ambiguous. We'll use the details page's wikitext (which lists players
# cleanly) when we need authoritative rosters. For now, just extract
# rank + team slug from filename.
SLUG_NORMALIZE = {
    "natus_vincere": "Natus Vincere",
    "the_mongolz": "The MongolZ",
    "gamerlegion": "GamerLegion",
    "gaimin_gladiators": "Gaimin Gladiators",
    "lynn_vision": "Lynn Vision",
    "ninjas_in_pyjamas": "Ninjas in Pyjamas",
    "thunder_downunder": "THUNDERdOWNUNDER",
    "100_thieves": "100 Thieves",
    "passion_ua": "Passion UA",
    "gentle_mates": "Gentle Mates",
    "fut": "FUT Esports",
    "eternal_fire": "Eternal Fire",
    "betboom": "BetBoom",
    "betclic": "Betclic",
    "fut_esports": "FUT Esports",
    "9z": "9z",
    "3dmax": "3DMAX",
    "wildcard": "Wildcard",
    "imperial": "Imperial",
    "og": "OG",
    "mibr": "MIBR",
    "navi": "Natus Vincere",
}


def normalize_team_slug(slug: str) -> str:
    s = slug.lower().strip()
    if s in SLUG_NORMALIZE:
        return SLUG_NORMALIZE[s]
    # Default: title-case, replace underscores with spaces
    return s.replace("_", " ").title()


def list_details(snap: date) -> list[dict]:
    """Return the per-team detail files for one snapshot, with parsed names."""
    iso = f"{snap.year}_{snap.month:02d}_{snap.day:02d}"
    try:
        files = get_json(f"{GH_API}/live/{snap.year}/details/{iso}",
                         cache_ttl=24 * 3600)
    except Exception:
        return []
    out = []
    for f in files:
        if f["type"] != "file":
            continue
        m = DETAILS_RE.match(f["name"])
        if not m:
            continue
        rank = int(m.group(1))
        slug = m.group(2)
        players_blob = m.group(3)
        out.append({
            "rank": rank,
            "team_slug": slug,
            "team_name": normalize_team_slug(slug),
            "players_blob": players_blob,   # joined by '-'
            "detail_path": f"live/{snap.year}/details/{iso}/{f['name']}",
        })
    return out


# Inside a detail .md, the roster is listed clearly. Format example:
# # Vitality
# | Player | ... |
# | --- | ... |
# | apEX | ... |
# | flameZ | ... |
PLAYER_TABLE_RE = re.compile(
    r"^\|\s*([A-Za-z0-9$_\.\-]+)\s*\|", re.MULTILINE
)


def parse_detail_roster(md: str) -> list[str]:
    """Return list of player handles from a detail .md page."""
    # Find a section that looks like a roster table
    lines = md.split("\n")
    handles = []
    in_table = False
    for line in lines:
        line = line.strip()
        if line.startswith("| Player") or line.startswith("|Player"):
            in_table = True
            continue
        if in_table:
            if not line.startswith("|"):
                break
            if "---" in line:
                continue
            cols = [c.strip() for c in line.strip("|").split("|")]
            if cols and cols[0]:
                handles.append(cols[0])
    if handles:
        return handles
    # Fallback: any markdown table row whose first column looks like a handle
    candidates = []
    for line in lines:
        m = re.match(r"^\|\s*([A-Za-z][A-Za-z0-9$_\.\-]{1,15})\s*\|", line)
        if m and "---" not in line:
            candidates.append(m.group(1))
    # First 5 unique ≠ "Player"
    seen, out = set(), []
    for c in candidates:
        if c.lower() in {"player", "team"}:
            continue
        if c not in seen:
            seen.add(c)
            out.append(c)
        if len(out) == 5:
            break
    return out


def fetch_detail_roster(detail_path: str) -> list[str]:
    md = get(f"{GH_RAW}/{detail_path}", cache_ttl=7 * 86400)
    return parse_detail_roster(md)


def latest_snapshot() -> date | None:
    snaps = list_snapshots([2026])
    return snaps[-1] if snaps else None


def ingest_global_snapshot(conn, snap: date, *,
                            with_rosters: bool = True) -> tuple[int, int]:
    """Pull one global VRS snapshot into vrs_history (and rosters)."""
    iso_dash = f"{snap.year}_{snap.month:02d}_{snap.day:02d}"
    url = f"{GH_RAW}/live/{snap.year}/standings_global_{iso_dash}.md"
    try:
        md = get(url, cache_ttl=7 * 86400)
    except Exception:
        return (0, 0)
    rows = parse_global_md(md)
    n_team, n_roster = 0, 0
    for r in rows:
        team_id = upsert_team(conn, r["team"], region=r["region"])
        conn.execute(
            "INSERT OR REPLACE INTO vrs_history "
            "(snapshot_date, team_id, region, points, rank) "
            "VALUES (?, ?, ?, ?, ?)",
            (snap.isoformat(), team_id, r["region"], r["points"], r["rank"]))
        n_team += 1
        if with_rosters:
            for p in r["players"][:5]:
                pid = upsert_player(conn, p)
                conn.execute(
                    "INSERT OR IGNORE INTO roster "
                    "(team_id, player_id, start_date, end_date, role) "
                    "VALUES (?, ?, ?, NULL, NULL)",
                    (team_id, pid, snap.isoformat()))
                n_roster += 1
    conn.commit()
    return (n_team, n_roster)


def ingest_rosters(conn, snap: date, top_n: int = 80) -> int:
    """Pull team rosters from the details/ folder for one snapshot."""
    details = list_details(snap)
    n = 0
    for d in details[:top_n]:
        try:
            handles = fetch_detail_roster(d["detail_path"])
        except Exception:
            continue
        if not handles:
            continue
        team_id = upsert_team(conn, d["team_name"])
        # Mark all previous open-ended roster rows as ended yesterday
        conn.execute(
            "UPDATE roster SET end_date = ? "
            "WHERE team_id = ? AND end_date IS NULL",
            (snap.isoformat(), team_id))
        for h in handles[:5]:
            player_id = upsert_player(conn, h)
            conn.execute(
                "INSERT OR IGNORE INTO roster "
                "(team_id, player_id, start_date, end_date, role) "
                "VALUES (?, ?, ?, NULL, NULL)",
                (team_id, player_id, snap.isoformat()))
            n += 1
    conn.commit()
    return n


def ingest_recent(conn, n_snapshots: int = 4) -> dict:
    snaps = list_snapshots([2025, 2026])[-n_snapshots:]
    out = {"global": {}, "rosters": {}}
    for s in snaps:
        nt, nr = ingest_global_snapshot(conn, s,
                                        with_rosters=(s == snaps[-1]))
        out["global"][s.isoformat()] = nt
        if s == snaps[-1]:
            out["rosters"][s.isoformat()] = nr
    return out
