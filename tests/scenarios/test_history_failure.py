"""The lights must not depend on the database in any way."""

from traffic_controller.domains.control.adapters.in_memory_signals import (
    InMemorySignals,
)
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.history.adapters.sqlite import (
    SqliteDecisionRepository,
)
from traffic_controller.domains.history.recorder import DecisionRecorder
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.shared.movements import ALL_MOVEMENTS

BUSY = {movement: 10 for movement in ALL_MOVEMENTS}


def run_lights(listener):
    controller = TrafficController(
        InMemorySignals(),
        SafetyGuard(),
        ControlSettings(),
        now=0,
        listener=listener,
    )
    return [controller.tick(BUSY, now) for now in range(300)]


def test_lights_are_identical_with_a_working_a_broken_and_no_database(tmp_path):
    working = SqliteDecisionRepository(tmp_path / "history.db")
    broken = SqliteDecisionRepository(tmp_path / "missing" / "history.db")

    expected = run_lights(listener=None)

    assert run_lights(DecisionRecorder(working)) == expected
    assert run_lights(DecisionRecorder(broken)) == expected
    assert len(working.recent(100)) > 5
