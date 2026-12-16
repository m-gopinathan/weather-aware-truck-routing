"""Unit tests for route-level risk metrics."""

import pytest

from core.geometry import segment_bounds
from core.metrics import compute_metrics
from core.risk import Risk


def test_miles_by_level_sums_to_total_and_avg_risk() -> None:
    """miles_by_level must sum to total_mi and avg_risk must be distance-weighted."""
    miles = [0.0, 25.0, 50.0, 75.0, 100.0]
    bounds = segment_bounds(miles, total_mi=100.0)
    # Stretches: 12.5, 25.0, 25.0, 25.0, 12.5
    levels = [Risk.LOW, Risk.MODERATE, Risk.HIGH, Risk.SEVERE, Risk.NO_TRAVEL]

    metrics = compute_metrics(bounds, levels, total_mi=100.0, duration_s=7200.0)

    assert sum(metrics.miles_by_level.values()) == pytest.approx(100.0)
    assert metrics.miles_by_level["LOW"] == pytest.approx(12.5)
    assert metrics.miles_by_level["MODERATE"] == pytest.approx(25.0)
    assert metrics.high_mi == pytest.approx(25.0)
    assert metrics.severe_mi == pytest.approx(25.0)
    assert metrics.no_travel_mi == pytest.approx(12.5)
    # (12.5*0 + 25*1 + 25*2 + 25*3 + 12.5*4) / 100 = 200 / 100 = 2.0
    assert metrics.avg_risk == pytest.approx(2.0)


def test_mismatched_bounds_and_levels_raises() -> None:
    """compute_metrics rejects mismatched bounds and levels."""
    with pytest.raises(ValueError):
        compute_metrics(
            [(0.0, 10.0)], [Risk.LOW, Risk.HIGH], total_mi=10.0, duration_s=600.0
        )
