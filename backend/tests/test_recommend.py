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
            "UNKNOWN": 0.0,
        },
        no_travel_mi=no_travel_mi,
        severe_mi=severe_mi,
        high_mi=high_mi,
        unknown_mi=0.0,
        avg_risk=avg_risk,
        duration_s=duration_s,
        distance_mi=distance_mi,
        classification="UNSAFE" if no_travel_mi > 0 else "CAUTION",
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
    assert "0.0 mi vs 25.0 mi" in rec.reason
    assert rec.all_blocked is False
    assert rec.unsafe_ids == []


def test_equal_within_tolerance_picks_faster() -> None:
    """Routes within tolerance (max(2.0, 1% of shortest)) tie-break by duration."""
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
    assert "250 min vs 283 min" in rec.reason


def test_no_travel_loses_to_clean_route_even_below_tolerance() -> None:
    """Any route with No Travel miles loses to a clean route and is marked unsafe."""
    rec = recommend(
        {
            "r1": _metrics(duration_s=14000.0, no_travel_mi=0.5, avg_risk=0.1),
            "r2": _metrics(
                duration_s=20000.0, no_travel_mi=0.0, severe_mi=30.0, avg_risk=1.5
            ),
        }
    )
    assert rec.best_id == "r2"
    assert rec.unsafe_ids == ["r1"]
    assert "0.0 mi vs 0.5 mi" in rec.reason
    assert rec.all_blocked is False


def test_all_blocked_flagged_and_picks_least_no_travel() -> None:
    """When all routes have No Travel miles, all_blocked=True and unsafe_ids has all."""
    rec = recommend(
        {
            "r1": _metrics(no_travel_mi=40.0, duration_s=14000.0),
            "r2": _metrics(no_travel_mi=12.0, duration_s=18000.0),
        }
    )
    assert rec.all_blocked is True
    assert rec.best_id == "r2"
    assert set(rec.unsafe_ids) == {"r1", "r2"}
    assert "No route meets the safety criteria" in rec.reason
