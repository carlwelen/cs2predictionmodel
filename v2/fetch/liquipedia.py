"""
Liquipedia MediaWiki API client.

Rules of the road (https://liquipedia.net/api-terms-of-use):
- User-Agent identifying who you are
- Max 1 req/2s for parse action, 1 req/30s for action=parse on large pages
- No bulk dumps

We're polite by default.
"""
from __future__ import annotations
import time
import urllib.parse
from .http import get_json

API = "https://liquipedia.net/counterstrike/api.php"
UA = {
    "User-Agent": (
        "cs2-pickems-research/0.1 "
        "(personal research; contact: carl.welen@outlook.com)"
    ),
}

_last_call = 0.0


def _throttle(min_gap: float = 2.5):
    global _last_call
    now = time.time()
    gap = now - _last_call
    if gap < min_gap:
        time.sleep(min_gap - gap)
    _last_call = time.time()


def query(params: dict, *, big_page: bool = False) -> dict:
    _throttle(30.0 if big_page else 2.5)
    params = dict(params)
    params.setdefault("format", "json")
    url = f"{API}?{urllib.parse.urlencode(params)}"
    return get_json(url, headers=UA, cache_ttl=24 * 3600)


def get_page_wikitext(title: str) -> str:
    data = query({"action": "parse", "page": title, "prop": "wikitext"},
                 big_page=True)
    return (data.get("parse", {}).get("wikitext", {}) or {}).get("*", "")


def get_event_brackets(event_title: str) -> str:
    """Fetch raw wikitext for an event page; parse upstream."""
    return get_page_wikitext(event_title)
