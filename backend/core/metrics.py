"""Route-level weather risk metrics computed from checkpoint segment bounds."""

from collections.abc import Sequence
from dataclasses import dataclass

from core.risk import Risk

UNKNOWN_KEY = "UNKNOWN"
CLASSIFICATION_SAFE = "SAFE"
CLASSIFICATION_CAUTION = "CAUTION"
CLASSIFICATION_UNSAFE = "UNSAFE"
CLASSIFICATION_INCOMPLETE = "INCOMPLETE"


@dataclass(frozen=True)
class RouteMetrics:
    """Aggregated risk-distance, classification, and duration metrics for a route."""

    miles_by_level: dict[str, float]
    no_travel_mi: float
    severe_mi: float
    high_mi: float
    unknown_mi: float
    avg_risk: float
    duration_s: float
    distance_mi: float
    classification: str


def compute_metrics(
    bounds: Sequence[tuple[float, float]],
    levels: Sequence[Risk | None],
    total_mi: float,
    duration_s: float,
) -> RouteMetrics:
    """Aggregate miles per risk level (including UNKNOWN) and distance-weighted avg risk."""
    if len(bounds) != len(levels):
        raise ValueError("bounds and levels must have the same length")

    miles_by_level: dict[str, float] = {r.name: 0.0 for r in Risk}
    miles_by_level[UNKNOWN_KEY] = 0.0

    weighted_sum = 0.0
    known_mi = 0.0

    for (lo, hi), level in zip(bounds, levels):
        stretch = max(0.0, hi - lo)
        if level is None:
            miles_by_level[UNKNOWN_KEY] += stretch
        else:
            miles_by_level[level.name] += stretch
            weighted_sum += stretch * int(level)
            known_mi += stretch

    avg_risk = weighted_sum / known_mi if known_mi > 0.0 else 0.0
    no_travel_mi = miles_by_level[Risk.NO_TRAVEL.name]
    severe_mi = miles_by_level[Risk.SEVERE.name]
    high_mi = miles_by_level[Risk.HIGH.name]
    moderate_mi = miles_by_level[Risk.MODERATE.name]
    unknown_mi = miles_by_level[UNKNOWN_KEY]

    if no_travel_mi > 0.0:
        classification = CLASSIFICATION_UNSAFE
    elif unknown_mi > 0.0:
        classification = CLASSIFICATION_INCOMPLETE
    elif severe_mi > 0.0 or high_mi > 0.0 or moderate_mi > 0.0:
        classification = CLASSIFICATION_CAUTION
    else:
        classification = CLASSIFICATION_SAFE

    return RouteMetrics(
        miles_by_level=miles_by_level,
        no_travel_mi=no_travel_mi,
        severe_mi=severe_mi,
        high_mi=high_mi,
        unknown_mi=unknown_mi,
        avg_risk=avg_risk,
        duration_s=duration_s,
        distance_mi=total_mi,
        classification=classification,
    )
