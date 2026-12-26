"""Decides whether sensor data can be trusted right now."""

import logging
from collections.abc import Mapping
from math import inf

from traffic_controller.domains.sensing.models import (
    SensorReading,
    SensorSettings,
)
from traffic_controller.domains.sensing.ports import SensorSource
from traffic_controller.domains.sensing.validation import find_problem
from traffic_controller.shared.movements import Movement

logger = logging.getLogger(__name__)


class SensorMonitor:
    """Data is untrusted at first, until enough good readings arrive."""

    def __init__(self, source: SensorSource, settings: SensorSettings) -> None:
        self._source = source
        self._settings = settings
        self._is_healthy = False
        self._good_streak = 0
        self._last_seen_at = -inf
        self._last_good: SensorReading | None = None
        self._lost_at: float | None = None

    @property
    def is_healthy(self) -> bool:
        return self._is_healthy

    def outage_seconds(self, now: float) -> float | None:
        """How long trusted data has been missing. None for a short gap."""
        if self._lost_at is None:
            return None
        seconds = now - self._lost_at
        return seconds if seconds >= self._settings.timeout_seconds else None

    def read(self, now: float) -> Mapping[Movement, int] | None:
        """Trusted vehicle counts, or None when there are none."""
        reading = self._fetch()
        if reading is not None and self._is_new(reading, now):
            self._record(reading)
        self._update_health(now)
        return self._last_good.vehicles if self._is_healthy else None

    def _fetch(self) -> SensorReading | None:
        try:
            return self._source.latest()
        except Exception:
            logger.exception("Sensor source failed")
            return None

    def _is_new(self, reading: SensorReading, now: float) -> bool:
        return self._last_seen_at < reading.received_at <= now

    def _record(self, reading: SensorReading) -> None:
        self._last_seen_at = reading.received_at
        problem = find_problem(reading, self._settings)
        if problem:
            logger.warning("Sensor reading rejected: %s", problem)
            self._good_streak = 0
            return
        self._last_good = reading
        self._good_streak += 1

    def _update_health(self, now: float) -> None:
        was_healthy = self._is_healthy
        if self._is_timed_out(now):
            self._is_healthy = False
            self._good_streak = 0
        elif self._good_streak >= self._settings.recovery_readings:
            self._is_healthy = True
        self._track_outage(now)
        if self._is_healthy != was_healthy:
            state = "recovered" if self._is_healthy else "lost"
            logger.warning("Sensor data %s", state)

    def _track_outage(self, now: float) -> None:
        if self._is_healthy:
            self._lost_at = None
        elif self._lost_at is None:
            last_good = self._last_good
            self._lost_at = last_good.received_at if last_good else now

    def _is_timed_out(self, now: float) -> bool:
        if self._last_good is None:
            return True
        age = now - self._last_good.received_at
        return age >= self._settings.timeout_seconds
