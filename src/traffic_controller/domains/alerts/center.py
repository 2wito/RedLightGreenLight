"""Collects everything that is wrong right now."""

import logging
from collections.abc import Mapping

from traffic_controller.domains.alerts.models import (
    Alert,
    AlertKind,
    StallSettings,
)
from traffic_controller.domains.alerts.stall_detector import StallDetector
from traffic_controller.domains.control.models import Light
from traffic_controller.shared.movements import Movement

logger = logging.getLogger(__name__)


class AlertCenter:
    def __init__(self, settings: StallSettings) -> None:
        self._stalls = StallDetector(settings)
        self.active: tuple[Alert, ...] = ()

    @property
    def stalled_movements(self) -> frozenset[Movement]:
        return frozenset(
            alert.movement
            for alert in self.active
            if alert.movement is not None
        )

    def update(
        self,
        vehicles: Mapping[Movement, int] | None,
        lights: Mapping[Movement, Light],
        outage_seconds: float | None,
        now: float,
    ) -> None:
        if vehicles is None:
            self._stalls.pause()
        else:
            self._stalls.update(vehicles, lights, now)
        alerts = [
            Alert(AlertKind.TRAFFIC_STALLED, seconds, movement)
            for movement, seconds in self._stalls.stalled(now).items()
        ]
        if outage_seconds is not None:
            alerts.insert(0, Alert(AlertKind.SENSORS_LOST, outage_seconds))
        self._log_changes(alerts)
        self.active = tuple(alerts)

    def _log_changes(self, alerts: list[Alert]) -> None:
        before = {(alert.kind, alert.movement) for alert in self.active}
        after = {(alert.kind, alert.movement) for alert in alerts}
        for kind, movement in after - before:
            logger.warning("Alert: %s %s", kind.value, movement or "")
        for kind, movement in before - after:
            logger.warning("Alert ended: %s %s", kind.value, movement or "")
