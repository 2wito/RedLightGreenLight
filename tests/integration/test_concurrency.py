"""Many clients at once, against a real server and a real database file."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import httpx
import pytest
import uvicorn

from traffic_controller.config import AppConfig
from traffic_controller.domains.control.emergency import EmergencySettings
from traffic_controller.domains.control.models import ControlMode, Decision
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.history.adapters.sqlite import (
    SqliteDecisionRepository,
)
from traffic_controller.domains.history.models import DecisionRecord
from traffic_controller.domains.intersection.conflicts import find_conflicts
from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import SelectionReason
from traffic_controller.main import create_app
from traffic_controller.shared.clock import SystemClock
from traffic_controller.shared.movements import Approach, Movement, Turn


class FastClock(SystemClock):
    """Runs 100 times faster than real time."""

    def now(self):
        return time.monotonic() * 100


@pytest.fixture
def server_url(tmp_path):
    config = AppConfig(
        database_path=tmp_path / "history.db",
        tick_seconds=0.01,
        demo=True,
        # Real minutes would pass in a moment with the fast clock.
        control=ControlSettings(
            emergency=EmergencySettings(timeout_seconds=1_000_000)
        ),
    )
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(config, FastClock()), port=0, log_level="error"
        )
    )
    thread = threading.Thread(target=server.run)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)
    assert not thread.is_alive()


def active_movements(lights):
    return [
        Movement(Approach(approach), Turn(turn))
        for approach, turns in lights.items()
        for turn, light in turns.items()
        if light != "red"
    ]


def test_the_same_emergency_from_many_clients_is_added_once(server_url):
    body = {"vehicle_id": "a", "approach": "north", "turn": "left"}

    def report(_):
        return httpx.post(f"{server_url}/emergencies", json=body).status_code

    with ThreadPoolExecutor(16) as pool:
        codes = list(pool.map(report, range(32)))

    assert sorted(codes) == [200] * 31 + [201]


def test_state_stays_consistent_under_mixed_load(server_url):
    stop_at = time.monotonic() + 3
    counts = {"through": 5, "left": 5, "right": 5}
    reading = {approach.value: counts for approach in Approach}

    def hammer(worker):
        seen = set()
        with httpx.Client(base_url=server_url) as client:
            while time.monotonic() < stop_at:
                vehicle = {
                    "vehicle_id": f"v{worker}",
                    "approach": list(Approach)[worker % 4].value,
                    "turn": "through",
                }
                responses = [
                    client.post("/readings", json=reading),
                    client.post("/emergencies", json=vehicle),
                    client.get("/decisions"),
                    client.delete(f"/emergencies/v{worker}"),
                ]
                assert all(r.status_code < 400 for r in responses), responses
                state = client.get("/state").json()
                active = active_movements(state["lights"])
                assert find_conflicts(active) == ()
                assert bool(active) == (state["stage"] != "all_red")
                seen.add((state["stage"], state["phase"]))
        return seen

    with ThreadPoolExecutor(8) as pool:
        seen = set().union(*pool.map(hammer, range(8)))

    assert len(seen) > 3  # the lights really changed during the test


def test_reading_history_never_loses_a_write(tmp_path):
    repository = SqliteDecisionRepository(tmp_path / "history.db")
    decision = Decision(
        Phase.NS_LEFT, 7, ControlMode.SMART, SelectionReason.OVERDUE
    )
    done = threading.Event()

    def read():
        while not done.is_set():
            repository.recent(50)

    with ThreadPoolExecutor(4) as pool:
        readers = [pool.submit(read) for _ in range(4)]
        try:
            for _ in range(100):
                repository.save(DecisionRecord(datetime.now(UTC), decision))
        finally:
            done.set()
        for reader in readers:
            reader.result()

    assert len(repository.recent(500)) == 100
