"""Situations that a person should know about."""

from dataclasses import dataclass
from enum import Enum
from math import isfinite

from traffic_controller.shared.movements import Movement


class AlertKind(Enum):
    SENSORS_LOST = "sensors_lost"
    TRAFFIC_STALLED = "traffic_stalled"


@dataclass(frozen=True)
class Alert:
    kind: AlertKind
    seconds: float  # how long it has been going on
    movement: Movement | None = None


@dataclass(frozen=True)
class StallSettings:
    """A lane is stalled when both limits pass and nobody has left it."""

    stalled_seconds: float = 120
    min_green_seconds: float = 20  # waiting on red alone is not a stall

    def __post_init__(self) -> None:
        if not all(isfinite(v) and v > 0 for v in vars(self).values()):
            raise ValueError("stall settings must be positive numbers")
