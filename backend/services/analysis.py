"""Trip analysis orchestration service."""

from datetime import UTC, datetime, timedelta
from typing import Any

from clients.mapbox import directions, ensure_three, summarize
from clients.openmeteo import fetch_weather
from core.geometry import (
    Profile,
    auto_interval,
    checkpoint_miles,
    locate,
    segment_bounds,
    slice_polyline,
)
from core.metrics import RouteMetrics, compute_metrics
from core.polyline import merge_risk_segments
from core.recommend import recommend
from core.risk import Risk, assess


def _iso_utc(dt: datetime) -> str:
    """Format a UTC datetime as ISO8601 with trailing Z."""
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _build_profile(route: dict[str, Any]) -> Profile:
    """Build a Profile from a Mapbox route dict across all legs."""
    coords = route["geometry"]["coordinates"]
    distances_m: list[float] = []
    durations_s: list[float] = []
    for leg in route.get("legs", []):
        ann = leg.get("annotation", {})
        distances_m.extend(ann.get("distance", []))
        durations_s.extend(ann.get("duration", []))
    return Profile.from_mapbox(coords, distances_m, durations_s)


def analyze_trip(
    origin: dict[str, Any],
    destination: dict[str, Any],
    departure: datetime,
    load_lb: int,
    interval: str,
) -> dict[str, Any]:
    """Analyze up to 3 routes for weather risk, checkpoints, and recommendation."""
    dep_utc = departure.astimezone(UTC)
    orig_xy = (float(origin["lng"]), float(origin["lat"]))
    dest_xy = (float(destination["lng"]), float(destination["lat"]))

    raw_routes = directions([orig_xy, dest_xy], alternatives=True)
    routes, notice = ensure_three(orig_xy, dest_xy, raw_routes)
    if not routes:
        return {
            "routes": [],
            "recommendation": {
                "best_id": "",
                "ranking": [],
                "reason": "No driving routes found between origin and destination.",
                "all_blocked": True,
            },
            "notice": "No driving routes found.",
        }

    profiles = [_build_profile(r) for r in routes]
    route_specs: list[dict[str, Any]] = []
    batch_lat_lng: list[tuple[float, float]] = []

    for idx, (raw_route, profile) in enumerate(zip(routes, profiles), start=1):
        step = auto_interval(profile.total_mi) if interval == "auto" else int(interval)
        miles = checkpoint_miles(profile.total_mi, step)
        located = [locate(profile, m) for m in miles]
        start_idx = len(batch_lat_lng)
        for lng, lat, _ in located:
            batch_lat_lng.append((lat, lng))
        route_specs.append(
            {
                "id": f"r{idx}",
                "raw": raw_route,
                "profile": profile,
                "step": step,
                "miles": miles,
                "located": located,
                "series_slice": (start_idx, len(batch_lat_lng)),
            }
        )

    max_sec = max((p.total_sec for p in profiles), default=0.0)
    start_date = dep_utc.date().isoformat()
    end_date = (
        (dep_utc + timedelta(seconds=max_sec) + timedelta(days=1)).date().isoformat()
    )
    all_series = fetch_weather(batch_lat_lng, start_date, end_date)

    analyzed_routes: list[dict[str, Any]] = []
    metrics_by_id: dict[str, RouteMetrics] = {}

    for spec in route_specs:
        profile: Profile = spec["profile"]
        miles: list[float] = spec["miles"]
        s_start, s_end = spec["series_slice"]
        route_series = all_series[s_start:s_end]

        checkpoints: list[dict[str, Any]] = []
        levels: list[Risk] = []

        for mile, (lng, lat, sec_offset), series in zip(
            miles, spec["located"], route_series
        ):
            eta = dep_utc + timedelta(seconds=sec_offset)
            wind = series.at("wind_speed_10m", eta)
            rain = series.at("rain", eta)
            snow = series.at("snowfall", eta)
            assessed = assess(wind, rain, snow, load_lb)
            levels.append(assessed.level)
            checkpoints.append(
                {
                    "mile": round(mile, 2),
                    "lat": round(lat, 5),
                    "lng": round(lng, 5),
                    "eta": _iso_utc(eta),
                    "wind_mph": round(wind, 1),
                    "rain_in_hr": round(rain, 2),
                    "snow_in_hr": round(snow, 2),
                    "level": int(assessed.level),
                    "reasons": assessed.reasons,
                }
            )

        bounds = segment_bounds(miles, total_mi=profile.total_mi)
        metrics = compute_metrics(bounds, levels, profile.total_mi, profile.total_sec)
        metrics_by_id[spec["id"]] = metrics

        raw_segments = [
            {"level": int(lvl), "coords": slice_polyline(profile, lo, hi)}
            for (lo, hi), lvl in zip(bounds, levels)
        ]
        risk_segments = merge_risk_segments(raw_segments)

        arrival = dep_utc + timedelta(seconds=profile.total_sec)
        analyzed_routes.append(
            {
                "id": spec["id"],
                "summary": summarize(spec["raw"]),
                "distance_mi": round(profile.total_mi, 1),
                "duration_s": round(profile.total_sec),
                "departure": _iso_utc(dep_utc),
                "arrival": _iso_utc(arrival),
                "interval_mi": spec["step"],
                "metrics": {
                    "miles_by_level": {
                        k: round(v, 2) for k, v in metrics.miles_by_level.items()
                    },
                    "severe_mi": round(metrics.severe_mi, 2),
                    "high_mi": round(metrics.high_mi, 2),
                    "no_travel_mi": round(metrics.no_travel_mi, 2),
                    "avg_risk": round(metrics.avg_risk, 2),
                },
                "checkpoints": checkpoints,
                "risk_segments": risk_segments,
            }
        )

    rec = recommend(metrics_by_id)
    response: dict[str, Any] = {
        "routes": analyzed_routes,
        "recommendation": {
            "best_id": rec.best_id,
            "ranking": rec.ranking,
            "reason": rec.reason,
            "all_blocked": rec.all_blocked,
        },
    }
    if notice:
        response["notice"] = notice
    return response
