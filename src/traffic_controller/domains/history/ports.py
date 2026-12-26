"""What the history domain needs from storage."""

from typing import Protocol

from traffic_controller.domains.history.models import DecisionRecord


class HistoryUnavailableError(Exception):
    """Storage cannot be read or written right now."""


class DecisionRepository(Protocol):
    """Both methods raise HistoryUnavailableError when storage fails."""

    def save(self, record: DecisionRecord) -> None: ...

    def recent(self, limit: int) -> list[DecisionRecord]:
        """The latest records, newest first."""
