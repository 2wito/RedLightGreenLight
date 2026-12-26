"""Runs the controller again and again, and keeps it safe if it fails."""

import asyncio
import logging
from collections.abc import Mapping

from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.sensing.health import SensorMonitor
from traffic_controller.shared.clock import Clock
from traffic_controller.shared.movements import Movement

logger = logging.getLogger(__name__)

_MISSED_TICKS_BEFORE_STALLED = 5


class ControlLoop:
    def __init__(
        self,
        controller: TrafficController,
        monitor: SensorMonitor,
        clock: Clock,
        tick_seconds: float,
    ) -> None:
        self._controller = controller
        self._monitor = monitor
        self._clock = clock
        self._tick_seconds = tick_seconds
        self._last_success: float | None = None
        self.vehicles: Mapping[Movement, int] | None = None

    async def run(self) -> None:
        while True:
            await asyncio.sleep(self._tick_seconds)
            self.step()

    def step(self) -> None:
        """One control step. An unexpected error turns everything red."""
        now = self._clock.now()
        try:
            self.vehicles = self._monitor.read(now)
            self._controller.tick(self.vehicles, now)
            self._last_success = now
        except Exception:
            logger.exception("Control step failed, switching to all red")
            self.stop_traffic()

    def stop_traffic(self) -> None:
        try:
            self._controller.force_all_red(self._clock.now())
        except Exception:
            logger.critical("Could not switch to all red", exc_info=True)

    def is_alive(self) -> bool:
        """False when no step has succeeded recently."""
        if self._last_success is None:
            return False
        silence = self._clock.now() - self._last_success
        return silence <= self._tick_seconds * _MISSED_TICKS_BEFORE_STALLED
