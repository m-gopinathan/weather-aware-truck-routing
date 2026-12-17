"""Unit tests for route-level risk metrics."""

import pytest

from core.geometry import segment_bounds
from core.metrics import (
    CLASSIFICATION_CAUTION,
    CLASSIFICATION_INCOMPLETE,
    CLASSIFICATION_SAFE,
    CLASSIFICATION_UNSAFE,
    compute_metrics,
)
from core.risk import Risk


def test_miles_by_level_sums_to_total_and_avg_risk() -> None:
    """miles_by_level (incl. UNKNOWN) sums to total_mi and avg_risk is weighted."""
    miles = [0.0, 25.0, 50.0, 75.0, 100.0]
    bounds = segment_bounds(miles, total_mi=100.0)
    levels = [Risk.LOW, Risk.MODERATE, Risk.HIGH, Risk.SEVERE, Risk.NO_TRAVEL]

    metrics = compute_metrics(bounds, levels, total_mi=100.0, duration_s=7200.0)

    assert sum(metrics.miles_by_level.values()) == pytest.approx(100.0)
    assert metrics.miles_by_level["LOW"] == pytest.approx(12.5)
    assert metrics.miles_by_level["MODERATE"] == pytest.approx(25.0)
    assert metrics.high_mi == pytest.approx(25.0)
    assert metrics.severe_mi == pytest.approx(25.0)
    assert metrics.no_travel_mi == pytest.approx(12.5)
    assert metrics.unknown_mi == 0.0
    assert metrics.avg_risk == pytest.approx(2.0)
    assert metrics.classification == CLASSIFICATION_UNSAFE


def test_missing_weather_tracked_as_unknown_and_not_safe() -> None:
    """Missing weather (None) goes into UNKNOWN, never LOW, and flags INCOMPLETE."""
    bounds = [(0.0, 50.0), (50.0, 100.0)]
    levels: list[Risk | None] = [Risk.LOW, None]

    metrics = compute_metrics(bounds, levels, total_mi=100.0, duration_s=3600.0)

    assert sum(metrics.miles_by_level.values()) == pytest.approx(100.0)
    assert metrics.miles_by_level["LOW"] == pytest.approx(50.0)
    assert metrics.unknown_mi == pytest.approx(50.0)
    assert metrics.avg_risk == pytest.approx(0.0)
    assert metrics.classification == CLASSIFICATION_INCOMPLETE


def test_safe_and_caution_classifications() -> None:
    """All-LOW complete route is SAFE; Moderate/High/Severe without No Travel is CAUTION."""
    safe = compute_metrics([(0.0, 50.0)], [Risk.LOW], total_mi=50.0, duration_s=1800.0)
    assert safe.classification == CLASSIFICATION_SAFE

    caution = compute_metrics(
        [(0.0, 50.0)], [Risk.MODERATE], total_mi=50.0, duration_s=1800.0
    )
    assert caution.classification == CLASSIFICATION_CAUTION


def test_mismatched_bounds_and_levels_raises() -> None:
    """compute_metrics rejects mismatched bounds and levels."""
    with pytest.raises(ValueError):
        compute_metrics(
            [(0.0, 10.0)], [Risk.LOW, Risk.HIGH], total_mi=10.0, duration_s=600.0
        )
