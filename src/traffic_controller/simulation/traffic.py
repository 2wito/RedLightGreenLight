"""Simulated vehicles: when they arrive, and how a queue drains."""

import random
from collections import deque
from collections.abc import Mapping

from traffic_controller.domains.control.models import Light, SignalFrame
from traffic_controller.shared.movements import ALL_MOVEMENTS, Movement

STARTUP_SECONDS = 2  # until the first vehicle moves after the light changes
HEADWAY_SECONDS = 2  # between vehicles leaving the same lane

Arrivals = Mapping[Movement, list[float]]


def generate_arrivals(
    vehicles_per_hour: Mapping[Movement, float], seconds: float, seed: int
) -> dict[Movement, list[float]]:
    """Random arrival times. The same seed always gives the same traffic."""
    rng = random.Random(seed)
    return {
        movement: _arrival_times(rng, flow, seconds)
        for movement, flow in vehicles_per_hour.items()
    }


def _arrival_times(
    rng: random.Random, vehicles_per_hour: float, seconds: float
) -> list[float]:
    times: list[float] = []
    if vehicles_per_hour <= 0:
        return times
    rate = vehicles_per_hour / 3600
    now = rng.expovariate(rate)
    while now < seconds:
        times.append(now)
        now += rng.expovariate(rate)
    return times


class NoSignals:
    """The simulation reads the frame returned by each tick instead."""

    def apply(self, frame: SignalFrame) -> None:
        pass


class Road:
    """One lane per movement. Each queue remembers when vehicles arrived."""

    def __init__(self, arrivals: Arrivals) -> None:
        self._upcoming = {m: deque(arrivals.get(m, ())) for m in ALL_MOVEMENTS}
        self._queues: dict[Movement, deque[float]] = {
            m: deque() for m in ALL_MOVEMENTS
        }
        self._next_departure: dict[Movement, float] = {}
        self.finished_waits: list[float] = []

    def queue_lengths(self) -> dict[Movement, int]:
        return {movement: len(q) for movement, q in self._queues.items()}

    def add_vehicle(self, movement: Movement, now: float) -> None:
        self._queues[movement].append(now)

    def admit(self, now: float) -> None:
        """Move vehicles that have arrived by now into the queues."""
        for movement, upcoming in self._upcoming.items():
            while upcoming and upcoming[0] <= now:
                self._queues[movement].append(upcoming.popleft())

    def release(self, lights: Mapping[Movement, Light], now: float) -> None:
        """Let at most one vehicle leave each green lane."""
        for movement, queue in self._queues.items():
            if lights.get(movement) is not Light.GREEN:
                self._next_departure.pop(movement, None)
                continue
            departure = self._next_departure.setdefault(
                movement, now + STARTUP_SECONDS
            )
            if queue and now >= departure:
                self.finished_waits.append(now - queue.popleft())
                self._next_departure[movement] = now + HEADWAY_SECONDS

    def all_waits(self, now: float) -> list[float]:
        """Includes vehicles still in a queue, so a jam cannot hide them."""
        unfinished = [now - t for queue in self._queues.values() for t in queue]
        return self.finished_waits + unfinished
