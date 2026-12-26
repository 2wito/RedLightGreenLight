"""What the sensing domain needs from the outside world."""

from typing import Protocol

from traffic_controller.domains.sensing.models import SensorReading


class SensorSource(Protocol):
    def latest(self) -> SensorReading | None:
        """The most recent reading, or None if there has not been one."""
