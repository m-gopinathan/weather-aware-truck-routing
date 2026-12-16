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


EPS = 1e-9
WIND_CUTS: tuple[float, ...] = (25, 35, 45, 55)
RAIN_CUTS: tuple[float, ...] = (0.10, 0.25, 0.50, 1.00 + EPS)
SNOW_CUTS: tuple[float, ...] = (0.5, 1.0, 2.0, 3.0 + EPS)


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
    level = max(wind, rain, snow)
    reasons: list[str] = []

    if wind_mph >= 55:
        level = Risk.NO_TRAVEL
        reasons.append("Wind >= 55 mph: no travel for any load")
    elif wind_mph >= 45 and load_lb > 30_000:
        level = Risk.NO_TRAVEL
        reasons.append("Wind 45-54 mph with load > 30,000 lb: no travel")
    elif 35 <= wind_mph < 45 and load_lb > 40_000:
        if level < Risk.SEVERE:
            reasons.append("Wind 35-44 mph with load > 40,000 lb: escalated to Severe")
        level = max(level, Risk.SEVERE)

    return CheckpointRisk(level=level, wind=wind, rain=rain, snow=snow, reasons=reasons)
