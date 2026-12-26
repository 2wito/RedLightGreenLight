"""Inputs, settings and result of the prioritization algorithm."""

from dataclasses import dataclass
from enum import Enum
from math import isfinite

from traffic_controller.domains.intersection.phases import Phase


@dataclass(frozen=True)
class MovementDemand:
    vehicles: int
    seconds_since_green: float

    def __post_init__(self) -> None:
        if self.vehicles < 0:
            raise ValueError("vehicles cannot be negative")
        if not isfinite(self.seconds_since_green) or self.seconds_since_green < 0:
            raise ValueError("seconds_since_green must be zero or more")


@dataclass(frozen=True)
class PrioritySettings:
    """Checked against simulated traffic only, not a real intersection."""

    wait_scale_seconds: float = 60  # a wait this long doubles a vehicle's weight
    max_wait_seconds: float = 120
    startup_seconds: float = 2
    seconds_per_vehicle: float = 2
    min_green_seconds: float = 7
    max_green_seconds: float = 90  # shorter greens waste time in an overload

    def __post_init__(self) -> None:
        if not all(isfinite(value) for value in vars(self).values()):
            raise ValueError("settings must be finite numbers")
        if self.startup_seconds < 0:
            raise ValueError("startup_seconds cannot be negative")
        if min(
            self.wait_scale_seconds,
            self.max_wait_seconds,
            self.seconds_per_vehicle,
            self.min_green_seconds,
        ) <= 0:
            raise ValueError("settings must be positive")
        if self.min_green_seconds > self.max_green_seconds:
            raise ValueError("min green cannot exceed max green")


class SelectionReason(Enum):
    HIGHEST_SCORE = "highest_score"
    OVERDUE = "overdue"
    NO_DEMAND = "no_demand"
    FIXED_CYCLE = "fixed_cycle"
    EMERGENCY = "emergency"


@dataclass(frozen=True)
class PhaseSelection:
    phase: Phase
    green_seconds: float
    reason: SelectionReason
