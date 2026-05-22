"""Orchestrator: pull all available data into the SQLite DB."""
from __future__ import annotations
import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from v2.db import init_db
from v2.fetch import vrs, polymarket, bo3 as bo3fetch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshots", type=int, default=6,
                    help="How many recent VRS snapshots to pull")
    ap.add_argument("--skip-vrs", action="store_true")
    ap.add_argument("--skip-polymarket", action="store_true")
    ap.add_argument("--skip-bo3", action="store_true")
    ap.add_argument("--bo3-pages", type=int, default=400,
                    help="Max pages to walk on bo3.gg (10 matches/page)")
    ap.add_argument("--bo3-team-pages", type=int, default=30)
    ap.add_argument("--bo3-min-date", type=str, default="2023-09-27")
    ap.add_argument("--bo3-no-maps", action="store_true",
                    help="Skip per-map fetches (faster, but loses map data)")
    args = ap.parse_args()

    conn = init_db()

    if not args.skip_vrs:
        print(f"[VRS] pulling {args.snapshots} most recent snapshots...")
        try:
            out = vrs.ingest_recent(conn, args.snapshots)
            g_total = sum(out["global"].values())
            r_total = sum(out["rosters"].values())
            print(f"[VRS] ingested {g_total} team-rank rows across "
                  f"{len(out['global'])} snapshots")
            for d, n in sorted(out["global"].items())[-3:]:
                print(f"        {d}: {n} teams")
            print(f"[VRS] ingested {r_total} roster-player rows")
        except Exception as e:
            import traceback; traceback.print_exc()
            print(f"[VRS] failed: {e}")

    if not args.skip_bo3:
        from datetime import date
        print(f"[bo3] pulling team directory ({args.bo3_team_pages} pages)...")
        try:
            n_teams = bo3fetch.ingest_team_directory(
                conn, max_pages=args.bo3_team_pages)
            print(f"[bo3] {n_teams} teams")
        except Exception as e:
            print(f"[bo3] team dir failed: {e}")
        y, mo, d = map(int, args.bo3_min_date.split("-"))
        print(f"[bo3] pulling matches since {args.bo3_min_date}, "
              f"up to {args.bo3_pages} pages...")
        try:
            out = bo3fetch.ingest_matches(
                conn,
                accept_tiers={"s", "a", "b"},
                min_date=date(y, mo, d),
                max_pages=args.bo3_pages,
                pull_maps=not args.bo3_no_maps)
            print(f"[bo3] kept {out['matches']} matches, "
                  f"{out['maps']} maps; "
                  f"walked {out['pages_walked']} pages "
                  f"(last date seen: {out['last_date_seen']})")
        except Exception as e:
            import traceback; traceback.print_exc()
            print(f"[bo3] matches failed: {e}")

    if not args.skip_polymarket:
        print("[Polymarket] fetching IEM Cologne 2026 outright market...")
        try:
            prices = polymarket.fetch_cologne_2026()
            if prices:
                print(f"[Polymarket] {len(prices)} team markets:")
                for r in sorted(prices, key=lambda x: -x["p"])[:12]:
                    print(f"        {r['team']:<22} {r['p']*100:5.1f}%")
            else:
                print("[Polymarket] no market data returned")
        except Exception as e:
            print(f"[Polymarket] failed: {e}")

    print("\nDone. DB at v2/cs2.db")


if __name__ == "__main__":
    main()
