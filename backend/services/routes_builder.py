"""Route generation service with via-point diversity and provider fallback."""

import hashlib
import json
from collections.abc import Sequence

from django.conf import settings
from django.core.cache import cache

from clients.routing.base import RawRoute, RoutingAdapter, RoutingError
from clients.routing.mock import MockRoutingAdapter
from clients.routing.ors import ORSRoutingAdapter
from clients.routing.osrm import OSRMRoutingAdapter
from core.geometry import M_PER_MI, bearing, haversine_mi, offset_point, overlap_ratio

TARGET_ROUTE_COUNT = 3
MAX_OVERLAP_RATIO = 0.80
MAX_DETOUR_RATIO = 1.50
MIN_OFFSET_MI = 15.0
MAX_OFFSET_MI = 60.0
OFFSET_FRACTION = 0.10
OFFSET_MULTIPLIERS = (1.0, 1.5, 0.6)

ADAPTERS: dict[str, RoutingAdapter] = {
    "ors": ORSRoutingAdapter(),
    "osrm": OSRMRoutingAdapter(),
    "mock": MockRoutingAdapter(),
}


def _cached_directions(
    provider: str,
    adapter: RoutingAdapter,
    waypoints: Sequence[tuple[float, float]],
    *,
    via_radiuses: Sequence[int] | None = None,
    alternatives: bool = False,
) -> list[RawRoute]:
    """Fetch directions with 6h cache keyed by 4-decimal waypoints + provider."""
    rounded = [[round(lng, 4), round(lat, 4)] for lng, lat in waypoints]
    key_payload = json.dumps(
        {
            "provider": provider,
            "waypoints": rounded,
            "via_radiuses": list(via_radiuses) if via_radiuses else None,
            "alternatives": alternatives,
        },
        sort_keys=True,
    ).encode("utf-8")
    cache_key = f"routing:{hashlib.md5(key_payload).hexdigest()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return list(cached)

    routes = adapter.directions(
        waypoints, via_radiuses=via_radiuses, alternatives=alternatives
    )
    cache.set(cache_key, routes, timeout=settings.ROUTING_CACHE_TTL)
    return routes


def _build_three_for_provider(
    provider: str,
    adapter: RoutingAdapter,
    origin: tuple[float, float],
    dest: tuple[float, float],
) -> tuple[list[RawRoute], list[str]]:
    """Generate up to 3 distinct routes for one provider using via-point detours."""
    notices: list[str] = []
    use_alts = provider in ("osrm", "mock")
    initial = _cached_directions(
        provider, adapter, [origin, dest], alternatives=use_alts
    )
    if not initial:
        return [], notices

    selected: list[RawRoute] = [initial[0]]
    shortest_m = initial[0].distance_m or 1.0

    for cand in initial[1:]:
        if len(selected) >= TARGET_ROUTE_COUNT:
            break
        if cand.distance_m <= MAX_DETOUR_RATIO * shortest_m and all(
            overlap_ratio(cand.coords, ex.coords) < MAX_OVERLAP_RATIO for ex in selected
        ):
            selected.append(cand)

    if len(selected) < TARGET_ROUTE_COUNT:
        straight_mi = haversine_mi(origin[0], origin[1], dest[0], dest[1])
        base_offset = max(
            MIN_OFFSET_MI, min(MAX_OFFSET_MI, OFFSET_FRACTION * straight_mi)
        )
        mid_lng = (origin[0] + dest[0]) / 2.0
        mid_lat = (origin[1] + dest[1]) / 2.0
        main_brng = bearing(origin[0], origin[1], dest[0], dest[1])

        for turn in (90.0, -90.0):
            if len(selected) >= TARGET_ROUTE_COUNT:
                break
            perp_brng = (main_brng + turn) % 360.0
            for mult in OFFSET_MULTIPLIERS:
                via = offset_point(mid_lng, mid_lat, perp_brng, base_offset * mult)
                cands = _cached_directions(
                    provider,
                    adapter,
                    [origin, via, dest],
                    via_radiuses=[-1, -1, -1],
                    alternatives=False,
                )
                accepted = False
                for cand in cands:
                    if cand.distance_m <= MAX_DETOUR_RATIO * shortest_m and all(
                        overlap_ratio(cand.coords, ex.coords) < MAX_OVERLAP_RATIO
                        for ex in selected
                    ):
                        selected.append(cand)
                        accepted = True
                        break
                if accepted:
                    break

    if len(selected) < TARGET_ROUTE_COUNT:
        notices.append(
            f"Only {len(selected)} distinct route(s) available within "
            f"{int(MAX_DETOUR_RATIO * 100)}% distance and <80% overlap limits "
            f"(shortest {shortest_m / M_PER_MI:.1f} mi)."
        )

    return selected[:TARGET_ROUTE_COUNT], notices


def build_routes(
    origin: tuple[float, float], dest: tuple[float, float]
) -> tuple[list[RawRoute], str, list[str]]:
    """Build up to 3 routes using ROUTING_PROVIDER with ordered fallbacks."""
    if settings.USE_MOCKS:
        routes, notices = _build_three_for_provider(
            "mock", ADAPTERS["mock"], origin, dest
        )
        return routes, "mock", notices

    chain: list[str] = [settings.ROUTING_PROVIDER]
    for fb in settings.ROUTING_FALLBACKS:
        if fb not in chain:
            chain.append(fb)

    last_error: RoutingError | None = None
    for idx, provider in enumerate(chain):
        adapter = ADAPTERS.get(provider)
        if adapter is None:
            continue
        try:
            routes, notices = _build_three_for_provider(provider, adapter, origin, dest)
            if not routes:
                continue
            if idx > 0:
                if provider == "osrm":
                    notices.insert(
                        0,
                        "Routes generated with OSRM fallback (car-based, 1.12x duration factor).",
                    )
                else:
                    notices.insert(0, f"Routes generated with {provider} fallback.")
            return routes, provider, notices
        except RoutingError as exc:
            last_error = exc
            continue

    if last_error is not None:
        raise last_error
    raise RoutingError("No driving routes found between origin and destination.")
