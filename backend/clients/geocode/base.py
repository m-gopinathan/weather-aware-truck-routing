"""Geocoding adapter dispatcher with 24h caching and mock support."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.cache import cache

from clients.geocode import ors as ors_geocoder
from clients.geocode import photon as photon_geocoder

MIN_QUERY_LEN = 3
MAX_RESULTS = 5
FIXTURES_DIR = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures"


class GeocodeError(Exception):
    """Raised when a geocoding provider fails or times out."""

    def __init__(self, message: str, *, is_timeout: bool = False) -> None:
        super().__init__(message)
        self.is_timeout = is_timeout


@lru_cache(maxsize=2)
def _load_mock_places() -> list[dict[str, Any]]:
    return list(
        json.loads((FIXTURES_DIR / "mapbox_geocode.json").read_text(encoding="utf-8"))
    )


def geocode(query: str) -> list[dict[str, Any]]:
    """Return up to 5 geocoded places as [{label, lat, lng}] (min 3 chars)."""
    q = query.strip()
    if len(q) < MIN_QUERY_LEN:
        return []

    if settings.USE_MOCKS:
        places = _load_mock_places()
        ql = q.lower()
        matches = [p for p in places if ql in p["label"].lower()]
        return (matches or places)[:MAX_RESULTS]

    provider = settings.GEOCODER
    key_raw = f"{provider}:{q.lower()}".encode()
    cache_key = f"geocode:{hashlib.md5(key_raw).hexdigest()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return list(cached)

    if provider == "ors" and settings.ORS_API_KEY:
        try:
            results = ors_geocoder.autocomplete(q, limit=MAX_RESULTS)
        except GeocodeError:
            results = photon_geocoder.autocomplete(q, limit=MAX_RESULTS)
    else:
        results = photon_geocoder.autocomplete(q, limit=MAX_RESULTS)

    cache.set(cache_key, results, timeout=settings.GEOCODE_CACHE_TTL)
    return results
