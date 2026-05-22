"""
Polymarket outright-winner odds for IEM Cologne 2026.

Polymarket has a public Gamma + CLOB API. The events endpoint is keyless.
We look up the IEM Cologne 2026 winner market and pull current order-book
mid-prices.
"""
from __future__ import annotations
from .http import get_json

GAMMA = "https://gamma-api.polymarket.com"


def find_event(slug_substring: str = "iem-cologne-major-2026") -> dict | None:
    """Search for the Cologne 2026 outright event."""
    # Gamma exposes /events?slug=...
    try:
        data = get_json(f"{GAMMA}/events?slug={slug_substring}-winner",
                        cache_ttl=3600)
    except Exception:
        data = []
    if isinstance(data, list) and data:
        return data[0]
    # Fall back to a broader search
    try:
        data = get_json(f"{GAMMA}/events?limit=200&active=true&tag_id=149",
                        cache_ttl=3600)
    except Exception:
        return None
    for e in data or []:
        if slug_substring in (e.get("slug") or ""):
            return e
    return None


def market_prices(event: dict) -> list[dict]:
    """Return list of {team, last_price} for each binary market."""
    out = []
    for m in event.get("markets", []):
        # Each "market" is a binary (will team X win the event?)
        name = m.get("groupItemTitle") or m.get("question") or ""
        last = m.get("lastTradePrice") or m.get("outcomePrices")
        if isinstance(last, str):
            # JSON-encoded list e.g. "[0.51, 0.49]"
            import json
            try:
                last = json.loads(last)[0]
            except Exception:
                continue
        if isinstance(last, list):
            try:
                last = float(last[0])
            except (TypeError, ValueError):
                continue
        if last is None:
            continue
        out.append({"team": name.strip(), "p": float(last)})
    return out


def fetch_cologne_2026() -> list[dict]:
    """One-shot: find the event and return team-prob list."""
    event = find_event()
    if not event:
        return []
    return market_prices(event)
