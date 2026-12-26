"""One simulated intersection, with a running summary of its waits."""

from collections.abc import Mapping
from dataclasses import dataclass

from traffic_controller.domains.control.models import Light
from traffic_controller.shared.movements import ALL_MOVEMENTS, Movement
from traffic_controller.simulation.traffic import Road


@dataclass(frozen=True)
class StreetStats:
    waiting: int
    passed: int
    average_wait: float  # includes vehicles that are still waiting


class Street:
    def __init__(self) -> None:
        self._road = Road({})
        self._passed = 0
        self._passed_wait = 0.0
        self.departures = {movement: 0 for movement in ALL_MOVEMENTS}

    def queue_lengths(self) -> dict[Movement, int]:
        return self._road.queue_lengths()

    def add_vehicle(self, movement: Movement, now: float) -> None:
        self._road.add_vehicle(movement, now)

    def step(self, lights: Mapping[Movement, Light], now: float) -> None:
        before = self.queue_lengths()
        self._road.release(lights, now)
        for movement, count in self.queue_lengths().items():
            self.departures[movement] += before[movement] - count
        self._passed += len(self._road.finished_waits)
        self._passed_wait += sum(self._road.finished_waits)
        self._road.finished_waits.clear()  # a long demo must not fill memory

    def reset_stats(self) -> None:
        self._passed = 0
        self._passed_wait = 0.0

    def stats(self, now: float) -> StreetStats:
        waits = self._road.all_waits(now)  # only vehicles still in a queue
        total = self._passed + len(waits)
        average = (self._passed_wait + sum(waits)) / total if total else 0
        return StreetStats(len(waits), self._passed, average)
