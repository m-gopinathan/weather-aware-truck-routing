"""Weather risk classification and load-based escalation rules."""

from dataclasses import dataclass, field
from enum import IntEnum


class Risk(IntEnum):
    """Discrete risk tiers ordered from safest to impassable."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# Threshold config block (continuous lower-inclusive boundaries)
EPS = 1e-9
WIND_CUTS: tuple[float, ...] = (25.0, 35.0, 45.0, 55.0)
RAIN_CUTS: tuple[float, ...] = (0.10, 0.25, 0.50, 1.00 + EPS)
SNOW_CUTS: tuple[float, ...] = (0.5, 1.0, 2.0, 3.0 + EPS)

WIND_NO_TRAVEL_ANY_MPH = 55.0
WIND_HEAVY_NO_TRAVEL_MPH = 45.0
LOAD_HEAVY_NO_TRAVEL_LB = 30_000
WIND_HEAVY_SEVERE_MPH = 35.0
LOAD_HEAVY_SEVERE_LB = 40_000

RISK_LABELS: dict[Risk, str] = {
    Risk.LOW: "Low",
    Risk.MODERATE: "Moderate",
    Risk.HIGH: "High",
    Risk.SEVERE: "Severe",
    Risk.NO_TRAVEL: "No Travel",
}


def _classify(value: float, cuts: tuple[float, ...]) -> Risk:
    """Return the highest Risk tier whose lower bound is <= value."""
    lvl = Risk.LOW
    for i, cut in enumerate(cuts, 1):
        if value >= cut:
            lvl = Risk(i)
    return lvl


@dataclass(frozen=True)
class CheckpointRisk:
    """Assessed risk breakdown for a single route checkpoint."""

    level: Risk
    base_level: Risk
    wind: Risk
    rain: Risk
    snow: Risk
    reasons: list[str] = field(default_factory=list)


def assess(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_lb: int,
) -> CheckpointRisk:
    """Classify checkpoint weather risk and apply truck load escalation rules."""
    wind = _classify(wind_mph, WIND_CUTS)
    rain = _classify(rain_in_hr, RAIN_CUTS)
    snow = _classify(snow_in_hr, SNOW_CUTS)
    base_level = max(wind, rain, snow)
    level = base_level
    reasons: list[str] = []

    wind_str = f"{wind_mph:g}"
    if wind_mph >= WIND_NO_TRAVEL_ANY_MPH:
        level = max(level, Risk.NO_TRAVEL)
        reasons.append(f"Wind {wind_str} mph: No Travel for any load")
    elif (
        WIND_HEAVY_NO_TRAVEL_MPH <= wind_mph < WIND_NO_TRAVEL_ANY_MPH
        and load_lb > LOAD_HEAVY_NO_TRAVEL_LB
    ):
        if level < Risk.NO_TRAVEL:
            reasons.append(
                f"Wind {wind_str} mph with {load_lb:,} lb load: "
                f"escalated from {RISK_LABELS[level]} to {RISK_LABELS[Risk.NO_TRAVEL]}"
            )
            level = Risk.NO_TRAVEL
    elif (
        WIND_HEAVY_SEVERE_MPH <= wind_mph < WIND_HEAVY_NO_TRAVEL_MPH
        and load_lb > LOAD_HEAVY_SEVERE_LB
        and level < Risk.SEVERE
    ):
        reasons.append(
            f"Wind {wind_str} mph with {load_lb:,} lb load: "
            f"escalated from {RISK_LABELS[level]} to {RISK_LABELS[Risk.SEVERE]}"
        )
        level = Risk.SEVERE

    return CheckpointRisk(
        level=level,
        base_level=base_level,
        wind=wind,
        rain=rain,
        snow=snow,
        reasons=reasons,
    )
