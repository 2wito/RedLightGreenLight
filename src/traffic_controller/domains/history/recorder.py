"""Stores every decision the controller reports."""

from collections.abc import Callable
from datetime import UTC, datetime

from traffic_controller.domains.control.models import Decision
from traffic_controller.domains.history.models import DecisionRecord
from traffic_controller.domains.history.ports import DecisionRepository


def _utc_now() -> datetime:
    return datetime.now(UTC)


class DecisionRecorder:
    def __init__(
        self,
        repository: DecisionRepository,
        utc_now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._repository = repository
        self._utc_now = utc_now

    def record(self, decision: Decision) -> None:
        self._repository.save(DecisionRecord(self._utc_now(), decision))
