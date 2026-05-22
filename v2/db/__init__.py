"""Tiny SQLite wrapper. Stdlib only."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from contextlib import contextmanager

DB_PATH = Path(__file__).resolve().parent.parent / "cs2.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def init_db(path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_PATH.read_text())
    conn.commit()
    return conn


@contextmanager
def cursor(conn: sqlite3.Connection):
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    finally:
        cur.close()


def upsert_team(conn, name: str, region: str = None,
                hltv_id: int = None, liquipedia_slug: str = None) -> int:
    cur = conn.execute("SELECT team_id FROM teams WHERE name = ?", (name,))
    row = cur.fetchone()
    if row:
        # Update non-null fields
        updates, params = [], []
        for col, val in [("region", region), ("hltv_id", hltv_id),
                         ("liquipedia_slug", liquipedia_slug)]:
            if val is not None:
                updates.append(f"{col} = ?")
                params.append(val)
        if updates:
            params.append(row["team_id"])
            conn.execute(f"UPDATE teams SET {', '.join(updates)} WHERE team_id = ?", params)
        return row["team_id"]
    cur = conn.execute(
        "INSERT INTO teams (name, region, hltv_id, liquipedia_slug) VALUES (?, ?, ?, ?)",
        (name, region, hltv_id, liquipedia_slug))
    return cur.lastrowid


def upsert_player(conn, handle: str, real_name: str = None,
                  country: str = None, hltv_id: int = None) -> int:
    cur = conn.execute("SELECT player_id FROM players WHERE handle = ?", (handle,))
    row = cur.fetchone()
    if row:
        return row["player_id"]
    cur = conn.execute(
        "INSERT INTO players (handle, real_name, country, hltv_id) VALUES (?, ?, ?, ?)",
        (handle, real_name, country, hltv_id))
    return cur.lastrowid
