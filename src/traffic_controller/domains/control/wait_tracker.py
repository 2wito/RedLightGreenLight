"""Remembers when each movement last had green."""

from collections.abc import Iterable, Mapping

from traffic_controller.domains.prioritization.models import MovementDemand
from traffic_controller.shared.movements import ALL_MOVEMENTS, Movement


class WaitTracker:
    def __init__(self, now: float) -> None:
        self._last_green = {movement: now for movement in ALL_MOVEMENTS}

    def mark_green(self, movements: Iterable[Movement], now: float) -> None:
        for movement in movements:
            self._last_green[movement] = now

    def build_demand(
        self, vehicles: Mapping[Movement, int], now: float
    ) -> dict[Movement, MovementDemand]:
        return {
            movement: MovementDemand(count, now - self._last_green[movement])
            for movement, count in vehicles.items()
        }
