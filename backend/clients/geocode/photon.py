"""Photon (Komoot / OSM) geocoding autocomplete adapter."""

from typing import Any

import requests

PHOTON_URL = "https://photon.komoot.io/api/"
REQUEST_TIMEOUT_S = 8


def _format_label(props: dict[str, Any]) -> str:
    parts = [
        props.get("name"),
        props.get("city") or props.get("town") or props.get("county"),
        props.get("state"),
        props.get("country"),
    ]
    deduped: list[str] = []
    for part in parts:
        if part:
            s = str(part).strip()
            if s and s not in deduped:
                deduped.append(s)
    return ", ".join(deduped)


def autocomplete(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Query Photon autocomplete and return [{label, lat, lng}]."""
    from clients.geocode.base import GeocodeError

    try:
        resp = requests.get(
            PHOTON_URL,
            params={"q": query, "limit": limit, "lang": "en"},
            headers={"User-Agent": "SpotterTruckRouter/1.0"},
            timeout=REQUEST_TIMEOUT_S,
        )
        resp.raise_for_status()
    except requests.Timeout as exc:
        raise GeocodeError(f"Photon geocode timed out: {exc}", is_timeout=True) from exc
    except requests.RequestException as exc:
        raise GeocodeError(f"Photon geocode failed: {exc}") from exc

    results: list[dict[str, Any]] = []
    for feat in resp.json().get("features", [])[:limit]:
        coords = feat.get("geometry", {}).get("coordinates", [])
        props = feat.get("properties", {})
        label = _format_label(props)
        if len(coords) >= 2 and label:
            results.append(
                {
                    "label": label,
                    "lat": float(coords[1]),
                    "lng": float(coords[0]),
                }
            )
    return results
