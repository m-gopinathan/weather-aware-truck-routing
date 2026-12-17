"""Route ranking and recommendation with distance-tolerance bucketing."""

from collections.abc import Mapping
from dataclasses import dataclass

from core.metrics import RouteMetrics

MIN_TOLERANCE_MI = 2.0
TOLERANCE_FRACTION = 0.01


@dataclass(frozen=True)
class Recommendation:
    """Recommended route ID, ranking, explanation, and safety flags."""

    best_id: str
    ranking: list[str]
    reason: str
    all_blocked: bool
    unsafe_ids: list[str]


def _sort_key(metrics: RouteMetrics, tol: float) -> tuple[int, int, int, float, float]:
    """Build the 5-tuple ranking key using tolerance-bucketed risk miles."""
    no_travel_bucket = (
        0 if metrics.no_travel_mi == 0.0 else max(1, round(metrics.no_travel_mi / tol))
    )
    return (
        no_travel_bucket,
        round(metrics.severe_mi / tol),
        round(metrics.high_mi / tol),
        round(metrics.avg_risk, 1),
        metrics.duration_s,
    )


def recommend(routes: Mapping[str, RouteMetrics]) -> Recommendation:
    """Rank candidate routes lexicographically and explain with real numbers."""
    if not routes:
        raise ValueError("At least one route is required for recommendation")

    min_dist = min(m.distance_mi for m in routes.values())
    tol = max(MIN_TOLERANCE_MI, TOLERANCE_FRACTION * min_dist)

    keys = {rid: _sort_key(m, tol) for rid, m in routes.items()}
    ranking = sorted(routes.keys(), key=lambda rid: keys[rid])
    best_id = ranking[0]
    unsafe_ids = [rid for rid, m in routes.items() if m.no_travel_mi > 0.0]
    all_blocked = len(unsafe_ids) == len(routes)

    best = routes[best_id]
    if all_blocked:
        reason = (
            "No route meets the safety criteria (all options contain No Travel "
            f"segments; lowest exposure is {best.no_travel_mi:.1f} mi)."
        )
    elif len(ranking) == 1:
        reason = (
            f"Only available route ({best.distance_mi:.1f} mi, "
            f"{best.duration_s / 60:.0f} min)"
        )
    else:
        runner_id = ranking[1]
        runner = routes[runner_id]
        best_key = keys[best_id]
        runner_key = keys[runner_id]

        if best_key[0] != runner_key[0]:
            reason = (
                f"Avoids No Travel segments ({best.no_travel_mi:.1f} mi vs "
                f"{runner.no_travel_mi:.1f} mi)"
            )
        elif best_key[1] != runner_key[1]:
            reason = (
                f"Lowest Severe weather exposure ({best.severe_mi:.1f} mi vs "
                f"{runner.severe_mi:.1f} mi)"
            )
        elif best_key[2] != runner_key[2]:
            reason = (
                f"Lowest High weather exposure ({best.high_mi:.1f} mi vs "
                f"{runner.high_mi:.1f} mi)"
            )
        elif best_key[3] != runner_key[3]:
            reason = (
                f"Lowest average risk ({best.avg_risk:.1f} vs {runner.avg_risk:.1f})"
            )
        else:
            reason = (
                f"Shortest travel time ({best.duration_s / 60:.0f} min vs "
                f"{runner.duration_s / 60:.0f} min)"
            )

    return Recommendation(
        best_id=best_id,
        ranking=ranking,
        reason=reason,
        all_blocked=all_blocked,
        unsafe_ids=unsafe_ids,
    )
