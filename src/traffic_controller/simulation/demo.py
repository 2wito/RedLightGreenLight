"""Live simulated traffic, so the page has something to show."""

import asyncio
import logging
import random
from collections.abc import Callable, Mapping

from traffic_controller.domains.control.models import Light
from traffic_controller.domains.sensing.models import SensorReading
from traffic_controller.shared.clock import Clock
from traffic_controller.shared.movements import ALL_MOVEMENTS, Movement
from traffic_controller.simulation.profiles import PROFILES
from traffic_controller.simulation.traffic import Road

logger = logging.getLogger(__name__)

MAX_QUEUE = 60  # a full street: vehicles beyond it take another road
_STEP_SECONDS = 1


class DemoTraffic:
    """Plays the part of the street and its sensors."""

    def __init__(
        self,
        send_reading: Callable[[SensorReading], None],
        current_lights: Callable[[], Mapping[Movement, Light]],
        clock: Clock,
        seed: int | None = None,
    ) -> None:
        self._send_reading = send_reading
        self._current_lights = current_lights
        self._clock = clock
        self._rng = random.Random(seed)
        self._road = Road({})
        self.profile = "balanced"
        self.sensors_connected = True

    def select_profile(self, name: str) -> None:
        if name not in PROFILES:
            raise ValueError(f"unknown profile: {name}")
        self.profile = name

    async def run(self) -> None:
        while True:
            await asyncio.sleep(_STEP_SECONDS)
            try:
                self.step()
            except Exception:
                logger.exception("Demo traffic step failed")

    def step(self) -> None:
        now = self._clock.now()
        self._add_arrivals(now)
        self._road.release(self._current_lights(), now)
        self._road.finished_waits.clear()  # not used here, and would only grow
        if self.sensors_connected:
            self._send_reading(SensorReading(self._road.queue_lengths(), now))

    def _add_arrivals(self, now: float) -> None:
        queues = self._road.queue_lengths()
        flows = PROFILES[self.profile]
        for movement in ALL_MOVEMENTS:
            chance = flows[movement] / 3600 * _STEP_SECONDS
            if queues[movement] < MAX_QUEUE and self._rng.random() < chance:
                self._road.add_vehicle(movement, now)
