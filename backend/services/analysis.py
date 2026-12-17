"""Trip analysis orchestration service."""

from datetime import UTC, datetime, timedelta
from typing import Any

from clients.openmeteo import c_to_f, describe_weather_code, fetch_weather
from clients.routing.base import RawRoute
from core.geometry import (
    Profile,
    auto_interval,
    checkpoint_miles,
    locate,
    miles_to_destination,
    segment_bounds,
)
from core.metrics import RouteMetrics, compute_metrics
from core.polyline import merge_risk_segments, slice_polyline
from core.recommend import recommend
from core.risk import Risk, assess
from services.routes_builder import build_routes

UNKNOWN_LEVEL = -1


def _iso_utc(dt: datetime) -> str:
    """Format a UTC datetime as ISO8601 with trailing Z."""
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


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

    raw_routes, provider, notices = build_routes(orig_xy, dest_xy)
    profiles = [r.to_profile() for r in raw_routes]

    route_specs: list[dict[str, Any]] = []
    batch_lat_lng: list[tuple[float, float]] = []

    for idx, (raw_route, profile) in enumerate(zip(raw_routes, profiles), start=1):
        step = auto_interval(profile.total_mi) if interval == "auto" else int(interval)
        miles = checkpoint_miles(profile.total_mi, step)
        located = [locate(profile, m) for m in miles]
        start_idx = len(batch_lat_lng)
        for lng, lat, _ in located:
            batch_lat_lng.append((lat, lng))
        route_specs.append(
            {
                "id": f"r{idx}",
                "name": f"Route {idx}",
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

    cov_from = next((s.coverage_from for s in all_series if s.coverage_from), None)
    cov_to = next((s.coverage_to for s in all_series if s.coverage_to), None)
    all_available = True

    analyzed_routes: list[dict[str, Any]] = []
    metrics_by_id: dict[str, RouteMetrics] = {}

    for spec in route_specs:
        raw_route: RawRoute = spec["raw"]
        profile: Profile = spec["profile"]
        miles: list[float] = spec["miles"]
        s_start, s_end = spec["series_slice"]
        route_series = all_series[s_start:s_end]

        checkpoints: list[dict[str, Any]] = []
        levels: list[Risk | None] = []
        seg_levels: list[int] = []

        for cp_idx, (mile, (lng, lat, sec_offset), series) in enumerate(
            zip(miles, spec["located"], route_series)
        ):
            eta = dep_utc + timedelta(seconds=sec_offset)
            wind = series.at("wind_speed_10m", eta)
            rain = series.at("rain", eta)
            snow = series.at("snowfall", eta)
            temp_c = series.at("temperature_2m", eta)
            w_code = series.code_at(eta)

            if wind is None or rain is None or snow is None:
                all_available = False
                levels.append(None)
                seg_levels.append(UNKNOWN_LEVEL)
                weather_obj = {
                    "wind_mph": None,
                    "rain_in_hr": None,
                    "snow_in_hr": None,
                    "temp_f": c_to_f(temp_c),
                    "description": "Forecast unavailable",
                    "available": False,
                }
                base_lvl = UNKNOWN_LEVEL
                final_lvl = UNKNOWN_LEVEL
                reasons = ["Forecast unavailable for checkpoint ETA"]
            else:
                assessed = assess(wind, rain, snow, load_lb)
                levels.append(assessed.level)
                seg_levels.append(int(assessed.level))
                weather_obj = {
                    "wind_mph": round(wind, 1),
                    "rain_in_hr": round(rain, 2),
                    "snow_in_hr": round(snow, 2),
                    "temp_f": c_to_f(temp_c),
                    "description": describe_weather_code(w_code),
                    "available": True,
                }
                base_lvl = int(assessed.base_level)
                final_lvl = int(assessed.level)
                reasons = assessed.reasons

            checkpoints.append(
                {
                    "id": f"{spec['id']}-cp-{cp_idx}",
                    "route_id": spec["id"],
                    "index": cp_idx,
                    "mile": round(mile, 2),
                    "miles_to_destination": round(
                        miles_to_destination(profile.total_mi, mile), 2
                    ),
                    "lat": round(lat, 5),
                    "lng": round(lng, 5),
                    "eta": _iso_utc(eta),
                    "cumulative_duration_s": round(sec_offset),
                    "weather": weather_obj,
                    "base_level": base_lvl,
                    "level": final_lvl,
                    "reasons": reasons,
                }
            )

        bounds = segment_bounds(miles, total_mi=profile.total_mi)
        metrics = compute_metrics(bounds, levels, profile.total_mi, profile.total_sec)
        metrics_by_id[spec["id"]] = metrics

        raw_segments = [
            {"level": lvl, "coords": slice_polyline(profile, lo, hi)}
            for (lo, hi), lvl in zip(bounds, seg_levels)
        ]
        risk_segments = merge_risk_segments(raw_segments)

        arrival = dep_utc + timedelta(seconds=profile.total_sec)
        analyzed_routes.append(
            {
                "id": spec["id"],
                "name": spec["name"],
                "summary": raw_route.summary,
                "distance_mi": round(profile.total_mi, 1),
                "duration_s": round(profile.total_sec),
                "departure": _iso_utc(dep_utc),
                "arrival": _iso_utc(arrival),
                "interval_mi": spec["step"],
                "checkpoint_count": len(checkpoints),
                "metrics": {
                    "miles_by_level": {
                        k: round(v, 2) for k, v in metrics.miles_by_level.items()
                    },
                    "severe_mi": round(metrics.severe_mi, 2),
                    "high_mi": round(metrics.high_mi, 2),
                    "no_travel_mi": round(metrics.no_travel_mi, 2),
                    "unknown_mi": round(metrics.unknown_mi, 2),
                    "avg_risk": round(metrics.avg_risk, 2),
                    "classification": metrics.classification,
                },
                "checkpoints": checkpoints,
                "risk_segments": risk_segments,
            }
        )

    if not all_available:
        notices.append(
            "Incomplete forecast: one or more checkpoints fall outside the weather forecast window."
        )

    rec = recommend(metrics_by_id)
    interval_display = "auto" if interval == "auto" else int(interval)
    return {
        "trip": {
            "origin": origin,
            "destination": destination,
            "departure": _iso_utc(dep_utc),
            "load_lb": load_lb,
            "interval_mi": interval_display,
            "provider": provider,
            "forecast_coverage": {
                "from": cov_from,
                "to": cov_to,
                "complete": all_available,
            },
        },
        "routes": analyzed_routes,
        "recommendation": {
            "best_id": rec.best_id,
            "ranking": rec.ranking,
            "reason": rec.reason,
            "all_blocked": rec.all_blocked,
            "unsafe_ids": rec.unsafe_ids,
        },
        "notices": notices,
    }
