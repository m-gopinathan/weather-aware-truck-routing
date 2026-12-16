"""Mapbox Geocoding and Directions API client."""

from collections import defaultdict
from typing import Any
from urllib.parse import quote

import requests
from django.conf import settings

from clients import mock
from core.geometry import bearing, offset_point, overlap_ratio

MAPBOX_GEOCODE_URL = "https://api.mapbox.com/geocoding/v5/mapbox.places/{query}.json"
MAPBOX_DIRECTIONS_URL = "https://api.mapbox.com/directions/v5/mapbox/driving/{coords}"
REQUEST_TIMEOUT_S = 10
DETOUR_OFFSET_MI = 20.0
MAX_OVERLAP_RATIO = 0.8
TARGET_ROUTE_COUNT = 3


def geocode(query: str) -> list[dict[str, Any]]:
    """Return up to 5 geocoded US/CA places as [{label, lat, lng}]."""
    if settings.USE_MOCKS:
        return mock.mock_geocode(query)

    url = MAPBOX_GEOCODE_URL.format(query=quote(query.strip()))
    resp = requests.get(
        url,
        params={
            "country": "us,ca",
            "limit": 5,
            "access_token": settings.MAPBOX_TOKEN,
        },
        timeout=REQUEST_TIMEOUT_S,
    )
    resp.raise_for_status()
    features = resp.json().get("features", [])
    results: list[dict[str, Any]] = []
    for feat in features[:5]:
        center = feat.get("center", [])
        if len(center) >= 2:
            results.append(
                {
                    "label": feat.get("place_name", ""),
                    "lat": float(center[1]),
                    "lng": float(center[0]),
                }
            )
    return results


def directions(
    coords: list[tuple[float, float]], alternatives: bool = True
) -> list[dict[str, Any]]:
    """Fetch Mapbox driving directions for [(lng, lat), ...]."""
    if settings.USE_MOCKS:
        return mock.mock_directions(coords, alternatives=alternatives)

    coord_str = ";".join(f"{lng:.6f},{lat:.6f}" for lng, lat in coords)
    url = MAPBOX_DIRECTIONS_URL.format(coords=coord_str)
    resp = requests.get(
        url,
        params={
            "alternatives": "true" if alternatives else "false",
            "geometries": "geojson",
            "overview": "full",
            "steps": "true",
            "annotations": "distance,duration",
            "access_token": settings.MAPBOX_TOKEN,
        },
        timeout=REQUEST_TIMEOUT_S,
    )
    resp.raise_for_status()
    return list(resp.json().get("routes", []))


def summarize(route: dict[str, Any]) -> str:
    """Summarize a route by its top two road refs/names by distance."""
    totals: dict[str, float] = defaultdict(float)
    for leg in route.get("legs", []):
        for step in leg.get("steps", []):
            label = step.get("ref") or step.get("name") or ""
            label = str(label).strip()
            if label:
                totals[label] += float(step.get("distance", 0.0))
    if not totals:
        return "Direct route"
    top = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:2]
    return "via " + ", ".join(name for name, _ in top)


def ensure_three(
    origin: tuple[float, float],
    dest: tuple[float, float],
    routes: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str | None]:
    """Ensure up to 3 distinct routes by probing perpendicular midpoint detours."""
    selected = list(routes[:TARGET_ROUTE_COUNT])
    if len(selected) >= TARGET_ROUTE_COUNT:
        return selected, None

    mid_lng = (origin[0] + dest[0]) / 2.0
    mid_lat = (origin[1] + dest[1]) / 2.0
    main_brng = bearing(origin[0], origin[1], dest[0], dest[1])

    for turn in (90.0, -90.0):
        if len(selected) >= TARGET_ROUTE_COUNT:
            break
        via = offset_point(
            mid_lng, mid_lat, (main_brng + turn) % 360.0, DETOUR_OFFSET_MI
        )
        candidates = directions([origin, via, dest], alternatives=False)
        for cand in candidates:
            cand_coords = cand.get("geometry", {}).get("coordinates", [])
            if not cand_coords:
                continue
            is_distinct = all(
                overlap_ratio(
                    cand_coords, existing.get("geometry", {}).get("coordinates", [])
                )
                < MAX_OVERLAP_RATIO
                for existing in selected
            )
            if is_distinct:
                selected.append(cand)
                break

    notice: str | None = None
    if len(selected) < TARGET_ROUTE_COUNT:
        notice = (
            f"Only {len(selected)} distinct route(s) available between these points."
        )
    return selected, notice
