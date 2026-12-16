"""Unit tests for route ranking and recommendation logic."""

from core.metrics import RouteMetrics
from core.recommend import recommend


def _metrics(
    *,
    distance_mi: float = 300.0,
    duration_s: float = 18000.0,
    no_travel_mi: float = 0.0,
    severe_mi: float = 0.0,
    high_mi: float = 0.0,
    avg_risk: float = 0.5,
) -> RouteMetrics:
    return RouteMetrics(
        miles_by_level={
            "LOW": max(0.0, distance_mi - no_travel_mi - severe_mi - high_mi),
            "MODERATE": 0.0,
            "HIGH": high_mi,
            "SEVERE": severe_mi,
            "NO_TRAVEL": no_travel_mi,
        },
        no_travel_mi=no_travel_mi,
        severe_mi=severe_mi,
        high_mi=high_mi,
        avg_risk=avg_risk,
        duration_s=duration_s,
        distance_mi=distance_mi,
    )


def test_fewer_severe_wins_even_if_slower() -> None:
    """A route with fewer Severe miles beats a faster route with more Severe miles."""
    rec = recommend(
        {
            "r1": _metrics(duration_s=15000.0, severe_mi=25.0, avg_risk=1.5),
            "r2": _metrics(duration_s=18000.0, severe_mi=0.0, avg_risk=1.0),
        }
    )
    assert rec.best_id == "r2"
    assert rec.ranking == ["r2", "r1"]
    assert "Severe miles" in rec.reason
    assert rec.all_blocked is False


def test_equal_within_tolerance_picks_faster() -> None:
    """Routes within tolerance (max(2.0, 1% of shortest)) tie-break by duration."""
    # Shortest distance = 300 mi -> tol = 3.0 mi.
    # 1.0 mi vs 0.0 mi -> round(1.0/3.0)=0 == round(0.0/3.0)=0.
    rec = recommend(
        {
            "r1": _metrics(
                distance_mi=300.0, duration_s=15000.0, severe_mi=1.0, avg_risk=0.42
            ),
            "r2": _metrics(
                distance_mi=320.0, duration_s=17000.0, severe_mi=0.0, avg_risk=0.44
            ),
        }
    )
    assert rec.best_id == "r1"
    assert "travel time" in rec.reason


def test_no_travel_loses_to_clean_route() -> None:
    """Any route with No Travel miles loses to a route without No Travel miles."""
    rec = recommend(
        {
            "r1": _metrics(duration_s=14000.0, no_travel_mi=10.0, avg_risk=0.5),
            "r2": _metrics(
                duration_s=20000.0, no_travel_mi=0.0, severe_mi=30.0, avg_risk=1.5
            ),
        }
    )
    assert rec.best_id == "r2"
    assert "No Travel miles" in rec.reason
    assert rec.all_blocked is False


def test_all_blocked_flagged_and_picks_least_no_travel() -> None:
    """When all routes have No Travel miles, all_blocked=True and least No Travel wins."""
    rec = recommend(
        {
            "r1": _metrics(no_travel_mi=40.0, duration_s=14000.0),
            "r2": _metrics(no_travel_mi=12.0, duration_s=18000.0),
        }
    )
    assert rec.all_blocked is True
    assert rec.best_id == "r2"
    assert "No Travel miles" in rec.reason
