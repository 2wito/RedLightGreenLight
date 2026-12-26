"""What the traffic lights show, and the timings that keep them safe."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from math import isfinite

from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import SelectionReason
from traffic_controller.shared.movements import Movement


class Light(Enum):
    RED = "red"
    YELLOW = "yellow"
    GREEN = "green"


class Stage(Enum):
    GREEN = "green"
    YELLOW = "yellow"
    ALL_RED = "all_red"


class ControlMode(Enum):
    SMART = "smart"
    FIXED = "fixed"
    EMERGENCY = "emergency"


@dataclass(frozen=True)
class Decision:
    """A choice to open a phase, and why it was made."""

    phase: Phase
    green_seconds: float
    mode: ControlMode
    reason: SelectionReason


@dataclass(frozen=True)
class SignalFrame:
    """The full state of the intersection at one moment."""

    stage: Stage
    phase: Phase | None
    lights: Mapping[Movement, Light]


@dataclass(frozen=True)
class SignalTimings:
    """Starting values for the MVP, not a traffic engineering standard."""

    min_green_seconds: float = 7
    yellow_seconds: float = 3
    all_red_seconds: float = 2

    def __post_init__(self) -> None:
        if not all(isfinite(v) and v > 0 for v in vars(self).values()):
            raise ValueError("signal timings must be positive numbers")
