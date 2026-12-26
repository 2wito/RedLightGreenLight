"""Live simulated traffic: the same vehicles meet two intersections.

One is run by the real controller. The other always uses the fixed cycle, so
the page can show the difference between them.
"""

import logging
import random
from collections.abc import Callable, Mapping

from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.models import Light
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.domains.sensing.models import SensorReading
from traffic_controller.shared.movements import (
    ALL_MOVEMENTS,
    Approach,
    Movement,
    Turn,
)
from traffic_controller.simulation.demo_clock import DemoClock
from traffic_controller.simulation.profiles import PROFILES
from traffic_controller.simulation.street import Street
from traffic_controller.simulation.traffic import NoSignals

logger = logging.getLogger(__name__)

MAX_QUEUE = 60  # a full street: vehicles beyond it take another road
_STEP_SECONDS = 1

Lights = Mapping[Movement, Light]


class DemoTraffic:
    """Plays the part of the streets and of the sensors."""

    def __init__(
        self,
        send_reading: Callable[[SensorReading], None],
        smart_lights: Callable[[], Lights],
        clock: DemoClock,
        settings: ControlSettings,
        seed: int | None = None,
    ) -> None:
        self._send_reading = send_reading
        self._smart_lights = smart_lights
        self.clock = clock
        self._rng = random.Random(seed)
        self.smart = Street()
        self.fixed = Street()
        self.fixed_controller = TrafficController(
            NoSignals(), SafetyGuard(), settings, clock.now()
        )
        self.fixed_frame = self.fixed_controller.tick(None, clock.now())
        self.profile = "balanced"
        self.sensors_connected = True
        self.blocked_approach: Approach | None = None

    def select_profile(self, name: str) -> None:
        """A new load also starts the comparison again."""
        if name not in PROFILES:
            raise ValueError(f"unknown profile: {name}")
        if name != self.profile:
            self.smart.reset_stats()
            self.fixed.reset_stats()
        self.profile = name

    async def run(self) -> None:
        while True:
            await self.clock.sleep(_STEP_SECONDS)
            try:
                self.step()
            except Exception:
                logger.exception("Demo traffic step failed")

    def step(self) -> None:
        now = self.clock.now()
        self._add_arrivals(now)
        self.smart.step(self._usable(self._smart_lights()), now)
        self.fixed_frame = self.fixed_controller.tick(None, now)
        self.fixed.step(self._usable(self.fixed_frame.lights), now)
        if self.sensors_connected:
            self._send_reading(SensorReading(self.smart.queue_lengths(), now))

    def add_vehicles(self, approach: Approach, count: int) -> int:
        """Send extra vehicles. Returns how many found room."""
        flows = PROFILES[self.profile]
        lanes = [Movement(approach, turn) for turn in Turn]
        chosen = self._rng.choices(
            lanes, weights=[flows[lane] for lane in lanes], k=count
        )
        now = self.clock.now()
        return sum(self._add_vehicle(movement, now) for movement in chosen)

    def _add_arrivals(self, now: float) -> None:
        flows = PROFILES[self.profile]
        for movement in ALL_MOVEMENTS:
            if self._rng.random() < flows[movement] / 3600 * _STEP_SECONDS:
                self._add_vehicle(movement, now)

    def _add_vehicle(self, movement: Movement, now: float) -> bool:
        """Each vehicle joins both streets or neither, to keep it fair."""
        smart, fixed = self.smart.queue_lengths(), self.fixed.queue_lengths()
        if max(smart[movement], fixed[movement]) >= MAX_QUEUE:
            return False
        self.smart.add_vehicle(movement, now)
        self.fixed.add_vehicle(movement, now)
        return True

    def _usable(self, lights: Lights) -> Lights:
        """Behind an accident nobody moves, whatever the light shows."""
        return {
            movement: light
            for movement, light in lights.items()
            if movement.approach is not self.blocked_approach
        }
