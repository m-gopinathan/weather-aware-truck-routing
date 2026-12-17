"""OpenRouteService (Pelias) geocoding autocomplete adapter."""

from typing import Any

import requests
from django.conf import settings

ORS_GEOCODE_URL = "https://api.heigit.org/openrouteservice/geocode/autocomplete"
REQUEST_TIMEOUT_S = 8


def autocomplete(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Query ORS Pelias autocomplete for US/CA places."""
    from clients.geocode.base import GeocodeError

    try:
        resp = requests.get(
            ORS_GEOCODE_URL,
            params={
                "api_key": settings.ORS_API_KEY,
                "text": query,
                "size": limit,
                "boundary.country": "US,CA",
            },
            timeout=REQUEST_TIMEOUT_S,
        )
        resp.raise_for_status()
    except requests.Timeout as exc:
        raise GeocodeError(f"ORS geocode timed out: {exc}", is_timeout=True) from exc
    except requests.RequestException as exc:
        raise GeocodeError(f"ORS geocode failed: {exc}") from exc

    results: list[dict[str, Any]] = []
    for feat in resp.json().get("features", [])[:limit]:
        coords = feat.get("geometry", {}).get("coordinates", [])
        props = feat.get("properties", {})
        label = props.get("label") or props.get("name") or ""
        if len(coords) >= 2 and label:
            results.append(
                {
                    "label": str(label),
                    "lat": float(coords[1]),
                    "lng": float(coords[0]),
                }
            )
    return results
