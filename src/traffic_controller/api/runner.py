"""Runs the controller again and again, and keeps it safe if it fails."""

import asyncio
import logging
from collections.abc import Mapping

from traffic_controller.domains.alerts.center import AlertCenter
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.models import SignalFrame
from traffic_controller.domains.prioritization.stalled import (
    limit_stalled_queues,
)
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
        alerts: AlertCenter,
        clock: Clock,
        tick_seconds: float,
    ) -> None:
        self._controller = controller
        self._monitor = monitor
        self._clock = clock
        self._tick_seconds = tick_seconds
        self.alerts = alerts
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
            frame = self._controller.tick(self._usable_demand(), now)
            self._last_success = now
        except Exception:
            logger.exception("Control step failed, switching to all red")
            self.stop_traffic()
        else:
            self._update_alerts(frame, now)

    def _usable_demand(self) -> Mapping[Movement, int] | None:
        """The page shows the real queues, the algorithm gets these."""
        if self.vehicles is None:
            return None
        return limit_stalled_queues(
            self.vehicles, self.alerts.stalled_movements
        )

    def _update_alerts(self, frame: SignalFrame, now: float) -> None:
        """Alerts only inform, so a failure here must not stop traffic."""
        try:
            outage = self._monitor.outage_seconds(now)
            self.alerts.update(self.vehicles, frame.lights, outage, now)
        except Exception:
            logger.exception("Could not update the alerts")
            self.alerts.active = ()  # an old alert must not limit a lane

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
