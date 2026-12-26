"""Keeps the decision history in a SQLite file."""

import logging
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from threading import Lock

from traffic_controller.domains.control.models import ControlMode, Decision
from traffic_controller.domains.history.models import DecisionRecord
from traffic_controller.domains.history.ports import HistoryUnavailableError
from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import SelectionReason

logger = logging.getLogger(__name__)

# Saving happens inside the control loop, so a locked file must fail quickly.
_LOCK_TIMEOUT_SECONDS = 0.2

Row = tuple[str, str, float, str, str]

_SCHEMA = """
    CREATE TABLE IF NOT EXISTS decisions (
        id INTEGER PRIMARY KEY,
        decided_at TEXT NOT NULL,
        phase TEXT NOT NULL,
        green_seconds REAL NOT NULL,
        mode TEXT NOT NULL,
        reason TEXT NOT NULL
    )
"""
_INSERT = """
    INSERT INTO decisions (decided_at, phase, green_seconds, mode, reason)
    VALUES (?, ?, ?, ?, ?)
"""
_SELECT_RECENT = """
    SELECT decided_at, phase, green_seconds, mode, reason
    FROM decisions ORDER BY id DESC LIMIT ?
"""


class SqliteDecisionRepository:
    """Opens the file for each call, so it recovers after a failure."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._prepare_lock = Lock()

    def save(self, record: DecisionRecord) -> None:
        with self._connect() as connection:
            connection.execute(_INSERT, _to_row(record))

    def recent(self, limit: int) -> list[DecisionRecord]:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        with self._connect() as connection:
            rows = connection.execute(_SELECT_RECENT, (limit,)).fetchall()
        return _readable_records(rows)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            with closing(
                sqlite3.connect(self._path, timeout=_LOCK_TIMEOUT_SECONDS)
            ) as connection:
                self._prepare(connection)
                with connection:
                    yield connection
        except sqlite3.Error as error:
            raise HistoryUnavailableError(str(error)) from error


    def _prepare(self, connection: sqlite3.Connection) -> None:
        """One thread at a time: SQLite fails if two switch to WAL at once."""
        with self._prepare_lock:
            (mode,) = connection.execute("PRAGMA journal_mode").fetchone()
            if mode != "wal":
                # WAL lets the API read while the controller writes.
                connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(_SCHEMA)


def _readable_records(rows: Iterable[Row]) -> list[DecisionRecord]:
    """Skips damaged rows, so one of them cannot hide all the others."""
    records = []
    for row in rows:
        try:
            records.append(_from_row(row))
        except (TypeError, ValueError):
            logger.warning("Skipped a damaged history row: %r", row)
    return records


def _to_row(record: DecisionRecord) -> Row:
    decision = record.decision
    return (
        record.decided_at.isoformat(),
        decision.phase.value,
        decision.green_seconds,
        decision.mode.value,
        decision.reason.value,
    )


def _from_row(row: Row) -> DecisionRecord:
    decided_at, phase, green_seconds, mode, reason = row
    decision = Decision(
        Phase(phase),
        float(green_seconds),
        ControlMode(mode),
        SelectionReason(reason),
    )
    return DecisionRecord(datetime.fromisoformat(decided_at), decision)
