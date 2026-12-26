"""Finds lanes where vehicles have green and still do not move."""

from collections.abc import Mapping
from dataclasses import dataclass

from traffic_controller.domains.alerts.models import StallSettings
from traffic_controller.domains.control.models import Light
from traffic_controller.shared.movements import Movement


@dataclass
class _Lane:
    vehicles: int
    last_moved: float
    green_seconds: float = 0  # collected since the lane last moved
    is_green: bool = False


class StallDetector:
    """A shorter queue means that a vehicle left, so the lane is moving."""

    def __init__(self, settings: StallSettings) -> None:
        self._settings = settings
        self._lanes: dict[Movement, _Lane] = {}
        self._updated_at = 0.0

    def update(
        self,
        vehicles: Mapping[Movement, int],
        lights: Mapping[Movement, Light],
        now: float,
    ) -> None:
        for movement, count in vehicles.items():
            lane = self._lanes.get(movement)
            if lane is None or count == 0 or count < lane.vehicles:
                lane = self._lanes[movement] = _Lane(count, last_moved=now)
            elif lane.is_green:
                lane.green_seconds += now - self._updated_at
            lane.vehicles = count
            lane.is_green = lights[movement] is Light.GREEN
        self._updated_at = now

    def pause(self) -> None:
        """No data: keep what is known, but do not count green time."""
        for lane in self._lanes.values():
            lane.is_green = False

    def stalled(self, now: float) -> dict[Movement, float]:
        """Seconds without movement, for each stalled lane."""
        return {
            movement: now - lane.last_moved
            for movement, lane in self._lanes.items()
            if now - lane.last_moved >= self._settings.stalled_seconds
            and lane.green_seconds >= self._settings.min_green_seconds
        }
