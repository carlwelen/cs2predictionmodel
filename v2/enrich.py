"""Hit /api/v1/games?match_id= for matches still missing map names.

The bulk match listing endpoint doesn't include map names, only the
boolean "team1 won this map" array. Per-map Glicko-2 needs the names,
so we backfill — but only for recent matches (the per-map signal decays
fast anyway, and old maps may have been retired from active duty).
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from v2.db import init_db
from v2.fetch import bo3 as bo3fetch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-matches", type=int, default=3000,
                     help="How many most-recent matches to enrich")
    args = ap.parse_args()
    conn = init_db()
    print(f"Enriching up to {args.max_matches} most-recent matches "
          f"with map names...")
    n = bo3fetch.enrich_with_map_names(conn, max_matches=args.max_matches)
    print(f"Enriched {n} map rows")
    # Stats
    r = conn.execute(
        "SELECT COUNT(*) c FROM maps_played WHERE map_name IS NOT NULL"
    ).fetchone()
    total = conn.execute("SELECT COUNT(*) c FROM maps_played").fetchone()
    print(f"Map name coverage: {r['c']}/{total['c']} = "
          f"{r['c']/max(1,total['c'])*100:.1f}%")


if __name__ == "__main__":
    main()
