import sqlite3
import time
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from traffic_controller.domains.control.models import ControlMode, Decision
from traffic_controller.domains.history.adapters.sqlite import (
    SqliteDecisionRepository,
)
from traffic_controller.domains.history.models import DecisionRecord
from traffic_controller.domains.history.ports import HistoryUnavailableError
from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import SelectionReason

START = datetime(2026, 1, 1, tzinfo=UTC)


def make_record(index=0):
    decision = Decision(
        phase=list(Phase)[index % len(Phase)],
        green_seconds=7.5 + index,
        mode=ControlMode.SMART,
        reason=SelectionReason.HIGHEST_SCORE,
    )
    return DecisionRecord(START + timedelta(seconds=index), decision)


def test_new_history_is_empty(tmp_path):
    assert SqliteDecisionRepository(tmp_path / "history.db").recent(10) == []


def test_records_survive_a_restart_unchanged(tmp_path):
    path = tmp_path / "history.db"
    SqliteDecisionRepository(path).save(make_record())

    assert SqliteDecisionRepository(path).recent(10) == [make_record()]


def test_recent_returns_the_newest_first_up_to_the_limit(tmp_path):
    repository = SqliteDecisionRepository(tmp_path / "history.db")
    for index in range(5):
        repository.save(make_record(index))

    assert repository.recent(2) == [make_record(4), make_record(3)]


@pytest.mark.parametrize("limit", [0, -1])
def test_limit_must_be_positive(tmp_path, limit):
    with pytest.raises(ValueError):
        SqliteDecisionRepository(tmp_path / "history.db").recent(limit)


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("phase", "flying"),
        ("decided_at", "yesterday"),
        ("green_seconds", "long"),
        ("mode", ""),
        ("reason", "because"),
    ],
)
def test_one_damaged_row_does_not_hide_the_others(tmp_path, column, value):
    path = tmp_path / "history.db"
    repository = SqliteDecisionRepository(path)
    for index in range(3):
        repository.save(make_record(index))
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            f"UPDATE decisions SET {column} = ? WHERE id = 2", (value,)
        )

    assert repository.recent(10) == [make_record(2), make_record(0)]


def test_corrupt_file_is_reported_as_unavailable(tmp_path):
    path = tmp_path / "history.db"
    path.write_bytes(b"this is not a database" * 100)
    repository = SqliteDecisionRepository(path)

    with pytest.raises(HistoryUnavailableError):
        repository.save(make_record())
    with pytest.raises(HistoryUnavailableError):
        repository.recent(1)


def test_saving_works_again_once_the_folder_is_back(tmp_path):
    folder = tmp_path / "missing"
    repository = SqliteDecisionRepository(folder / "history.db")
    with pytest.raises(HistoryUnavailableError):
        repository.save(make_record())

    folder.mkdir()
    repository.save(make_record())

    assert repository.recent(1) == [make_record()]


def test_locked_database_fails_fast(tmp_path):
    path = tmp_path / "history.db"
    repository = SqliteDecisionRepository(path)
    repository.save(make_record())

    with closing(sqlite3.connect(path)) as other:
        other.execute("BEGIN IMMEDIATE")
        started = time.monotonic()
        with pytest.raises(HistoryUnavailableError):
            repository.save(make_record(1))
        assert time.monotonic() - started < 1


def test_reading_does_not_block_writing(tmp_path):
    path = tmp_path / "history.db"
    repository = SqliteDecisionRepository(path)
    repository.save(make_record())

    with closing(sqlite3.connect(path)) as reader:
        reader.execute("BEGIN")
        reader.execute("SELECT * FROM decisions").fetchall()
        repository.save(make_record(1))

    assert len(repository.recent(10)) == 2
