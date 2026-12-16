"""Route ranking and recommendation with distance-tolerance bucketing."""

from collections.abc import Mapping
from dataclasses import dataclass

from core.metrics import RouteMetrics

MIN_TOLERANCE_MI = 2.0
TOLERANCE_FRACTION = 0.01
CRITERIA_LABELS = (
    "No Travel miles",
    "Severe miles",
    "High miles",
    "average risk",
    "travel time",
)


@dataclass(frozen=True)
class Recommendation:
    """Recommended route ID, full ranking, explanation, and all-blocked flag."""

    best_id: str
    ranking: list[str]
    reason: str
    all_blocked: bool


def _sort_key(metrics: RouteMetrics, tol: float) -> tuple[int, int, int, float, float]:
    """Build the 5-tuple ranking key using tolerance-bucketed risk miles."""
    return (
        round(metrics.no_travel_mi / tol),
        round(metrics.severe_mi / tol),
        round(metrics.high_mi / tol),
        round(metrics.avg_risk, 1),
        metrics.duration_s,
    )


def recommend(routes: Mapping[str, RouteMetrics]) -> Recommendation:
    """Rank candidate routes and return the recommended route with reason."""
    if not routes:
        raise ValueError("At least one route is required for recommendation")

    min_dist = min(m.distance_mi for m in routes.values())
    tol = max(MIN_TOLERANCE_MI, TOLERANCE_FRACTION * min_dist)

    keys = {rid: _sort_key(m, tol) for rid, m in routes.items()}
    ranking = sorted(routes.keys(), key=lambda rid: keys[rid])
    best_id = ranking[0]
    all_blocked = all(m.no_travel_mi > 0.0 for m in routes.values())

    if len(ranking) == 1:
        reason = "Only available route"
    else:
        best_key = keys[best_id]
        runner_key = keys[ranking[1]]
        reason = "Lowest travel time among the options"
        for idx, label in enumerate(CRITERIA_LABELS):
            if best_key[idx] != runner_key[idx]:
                reason = f"Lowest {label} among the options"
                break

    return Recommendation(
        best_id=best_id,
        ranking=ranking,
        reason=reason,
        all_blocked=all_blocked,
    )
