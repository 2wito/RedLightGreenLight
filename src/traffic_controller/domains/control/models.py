"""What the traffic lights show, and the timings that keep them safe."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from math import isfinite

from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import SelectionReason
from traffic_controller.shared.movements import Movement


# A mistake in the settings must not remove the clearance between phases.
_SHORTEST_SAFE_SECONDS = {
    "min_green_seconds": 5,
    "yellow_seconds": 3,
    "all_red_seconds": 1,
}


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
        for name, shortest in _SHORTEST_SAFE_SECONDS.items():
            seconds = getattr(self, name)
            if not isfinite(seconds) or seconds < shortest:
                raise ValueError(f"{name} must be at least {shortest}")
