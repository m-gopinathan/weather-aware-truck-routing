"""Route-level weather risk metrics computed from checkpoint segment bounds."""

from collections.abc import Sequence
from dataclasses import dataclass

from core.risk import Risk


@dataclass(frozen=True)
class RouteMetrics:
    """Aggregated risk-distance and duration metrics for a single route."""

    miles_by_level: dict[str, float]
    no_travel_mi: float
    severe_mi: float
    high_mi: float
    avg_risk: float
    duration_s: float
    distance_mi: float


def compute_metrics(
    bounds: Sequence[tuple[float, float]],
    levels: Sequence[Risk],
    total_mi: float,
    duration_s: float,
) -> RouteMetrics:
    """Aggregate miles per risk level and distance-weighted average risk (0-4)."""
    if len(bounds) != len(levels):
        raise ValueError("bounds and levels must have the same length")

    miles_by_level: dict[str, float] = {r.name: 0.0 for r in Risk}
    weighted_sum = 0.0

    for (lo, hi), level in zip(bounds, levels):
        stretch = max(0.0, hi - lo)
        miles_by_level[level.name] += stretch
        weighted_sum += stretch * int(level)

    avg_risk = weighted_sum / total_mi if total_mi > 0.0 else 0.0
    return RouteMetrics(
        miles_by_level=miles_by_level,
        no_travel_mi=miles_by_level[Risk.NO_TRAVEL.name],
        severe_mi=miles_by_level[Risk.SEVERE.name],
        high_mi=miles_by_level[Risk.HIGH.name],
        avg_risk=avg_risk,
        duration_s=duration_s,
        distance_mi=total_mi,
    )
