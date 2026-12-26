"""What the sensors report, and when it can be trusted."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite

from traffic_controller.shared.movements import Movement


@dataclass(frozen=True)
class SensorReading:
    """Waiting vehicles per movement. Unchecked until it is validated."""

    vehicles: Mapping[Movement, int]
    received_at: float


@dataclass(frozen=True)
class SensorSettings:
    timeout_seconds: float = 5
    recovery_readings: int = 3
    max_vehicles: int = 200  # a higher count in one lane is a sensor fault

    def __post_init__(self) -> None:
        if not all(isfinite(v) and v > 0 for v in vars(self).values()):
            raise ValueError("sensor settings must be positive numbers")
