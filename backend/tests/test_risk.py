"""Unit tests for weather risk classification and load escalation rules."""

import pytest

from core.risk import Risk, assess


@pytest.mark.parametrize(
    ("wind_mph", "load_lb", "expected"),
    [
        (24.9, 50_000, Risk.LOW),
        (25.0, 20_000, Risk.MODERATE),
        (34.0, 50_000, Risk.MODERATE),
        (35.0, 20_000, Risk.HIGH),
        (44.0, 20_000, Risk.HIGH),
        (35.0, 40_000, Risk.HIGH),
        (35.0, 40_001, Risk.SEVERE),
        (45.0, 30_000, Risk.SEVERE),
        (45.0, 30_001, Risk.NO_TRAVEL),
        (54.0, 30_000, Risk.SEVERE),
        (54.0, 60_000, Risk.NO_TRAVEL),
        (55.0, 1_000, Risk.NO_TRAVEL),
        (55.0, 80_000, Risk.NO_TRAVEL),
    ],
)
def test_wind_thresholds_and_load_rules(
    wind_mph: float, load_lb: int, expected: Risk
) -> None:
    """Verify all required wind boundaries and load-weight escalation thresholds."""
    result = assess(wind_mph=wind_mph, rain_in_hr=0.0, snow_in_hr=0.0, load_lb=load_lb)
    assert result.level == expected


@pytest.mark.parametrize(
    ("rain_in_hr", "expected"),
    [
        (0.09, Risk.LOW),
        (0.10, Risk.MODERATE),
        (0.25, Risk.HIGH),
        (0.50, Risk.SEVERE),
        (1.00, Risk.SEVERE),
        (1.01, Risk.NO_TRAVEL),
    ],
)
def test_rain_thresholds(rain_in_hr: float, expected: Risk) -> None:
    """Verify rain intensity boundaries (No Travel is strictly > 1.00 in/hr)."""
    result = assess(wind_mph=0.0, rain_in_hr=rain_in_hr, snow_in_hr=0.0, load_lb=20_000)
    assert result.level == expected
    assert result.base_level == expected
    assert result.rain == expected


@pytest.mark.parametrize(
    ("snow_in_hr", "expected"),
    [
        (0.4, Risk.LOW),
        (0.5, Risk.MODERATE),
        (1.0, Risk.HIGH),
        (2.0, Risk.SEVERE),
        (3.0, Risk.SEVERE),
        (3.01, Risk.NO_TRAVEL),
    ],
)
def test_snow_thresholds(snow_in_hr: float, expected: Risk) -> None:
    """Verify snow intensity boundaries (No Travel is strictly > 3.0 in/hr)."""
    result = assess(wind_mph=0.0, rain_in_hr=0.0, snow_in_hr=snow_in_hr, load_lb=20_000)
    assert result.level == expected
    assert result.base_level == expected
    assert result.snow == expected


def test_worst_factor_wins_load_never_reduces_and_real_reasons() -> None:
    """Worst factor wins, load rules never lower severity, and reasons use real values."""
    rain_wins = assess(wind_mph=10.0, rain_in_hr=0.75, snow_in_hr=0.0, load_lb=20_000)
    assert rain_wins.base_level == Risk.SEVERE
    assert rain_wins.level == Risk.SEVERE
    assert rain_wins.reasons == []

    escalated = assess(wind_mph=41.0, rain_in_hr=0.0, snow_in_hr=0.0, load_lb=45_000)
    assert escalated.base_level == Risk.HIGH
    assert escalated.level == Risk.SEVERE
    assert escalated.reasons == [
        "Wind 41 mph with 45,000 lb load: escalated from High to Severe"
    ]

    # Load rule (35-44 & >40k -> at least Severe) must never downgrade NO_TRAVEL snow.
    snow_wins = assess(wind_mph=40.0, rain_in_hr=0.0, snow_in_hr=3.5, load_lb=45_000)
    assert snow_wins.base_level == Risk.NO_TRAVEL
    assert snow_wins.level == Risk.NO_TRAVEL
    assert snow_wins.reasons == []
