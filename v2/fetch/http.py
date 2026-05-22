"""Tiny HTTP client built on urllib. Caches GETs to disk."""
from __future__ import annotations
import gzip
import hashlib
import json
import time
import urllib.request
import urllib.error
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


DEFAULT_HEADERS = {
    # A normal-ish Chromium fingerprint. HLTV's Cloudflare will still
    # likely block; this is fine for VRS/Liquipedia/GitHub/Polymarket.
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/json,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def _cache_key(url: str, headers: dict) -> Path:
    h = hashlib.sha256()
    h.update(url.encode())
    h.update(json.dumps(sorted(headers.items())).encode())
    return CACHE_DIR / (h.hexdigest()[:24] + ".gz")


def get(url: str, headers: dict = None, *,
        timeout: float = 20.0, max_retries: int = 3,
        cache_ttl: float = 24 * 3600, force_refresh: bool = False) -> str:
    """GET a URL, cache to disk, return decoded text."""
    hdrs = dict(DEFAULT_HEADERS)
    if headers:
        hdrs.update(headers)

    key = _cache_key(url, hdrs)
    if not force_refresh and key.exists():
        age = time.time() - key.stat().st_mtime
        if age < cache_ttl:
            with gzip.open(key, "rt", encoding="utf-8") as fh:
                return fh.read()

    last_err = None
    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                # Handle gzip transparently
                if resp.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                text = data.decode("utf-8", errors="replace")
            with gzip.open(key, "wt", encoding="utf-8") as fh:
                fh.write(text)
            return text
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 503):
                time.sleep(2 ** attempt * 3)
                continue
            if e.code in (403, 401):
                # Cloudflare / auth — no point retrying
                raise
            time.sleep(2 ** attempt)
        except urllib.error.URLError as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"GET {url} failed after {max_retries} attempts: {last_err}")


def get_json(url: str, **kwargs) -> dict:
    return json.loads(get(url, **kwargs))
