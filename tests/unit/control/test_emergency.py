import pytest

from traffic_controller.domains.control.emergency import (
    EmergencyQueue,
    EmergencyQueueFullError,
    EmergencyRequest,
    EmergencySettings,
    clearing_phase,
)
from traffic_controller.domains.intersection.phases import (
    PHASE_MOVEMENTS,
    Phase,
)
from traffic_controller.shared.movements import (
    ALL_MOVEMENTS,
    Approach,
    Movement,
    Turn,
)

FIRST = EmergencyRequest("ambulance-1", Movement(Approach.NORTH, Turn.THROUGH))
SECOND = EmergencyRequest("fire-2", Movement(Approach.EAST, Turn.LEFT))


@pytest.fixture
def queue():
    return EmergencyQueue(EmergencySettings(timeout_seconds=60))


@pytest.mark.parametrize("movement", ALL_MOVEMENTS, ids=str)
def test_clearing_phase_opens_the_whole_approach(movement):
    movements = PHASE_MOVEMENTS[clearing_phase(movement)]

    assert movement in movements
    assert {item.approach for item in movements} == {movement.approach}


def test_empty_queue_has_no_active_request(queue):
    assert queue.active(0) is None


def test_first_reported_is_served_first(queue):
    queue.add(FIRST)
    queue.add(SECOND)
    assert queue.active(0) == FIRST

    assert queue.clear("ambulance-1")
    assert queue.active(10) == SECOND


def test_waiting_request_can_be_cleared(queue):
    queue.add(FIRST)
    queue.add(SECOND)

    assert queue.clear("fire-2")
    assert queue.active(0) == FIRST
    queue.clear("ambulance-1")
    assert queue.active(1) is None


def test_clearing_an_unknown_id_reports_false(queue):
    assert not queue.clear("unknown")


def test_active_request_expires(queue):
    queue.add(FIRST)
    queue.active(100)

    assert queue.active(159.9) == FIRST
    assert queue.active(160) is None


def test_time_spent_waiting_does_not_count_towards_the_timeout(queue):
    queue.add(FIRST)
    queue.add(SECOND)
    queue.active(0)

    assert queue.active(60) == SECOND
    assert queue.active(119) == SECOND
    assert queue.active(120) is None


def test_repeated_report_does_not_extend_the_timeout(queue):
    assert queue.add(FIRST)
    queue.active(0)

    assert not queue.add(FIRST)
    assert queue.active(60) is None


def test_expired_vehicle_can_report_again(queue):
    queue.add(FIRST)
    queue.active(0)
    queue.active(60)

    assert queue.add(FIRST)
    assert queue.active(61) == FIRST


@pytest.mark.parametrize("seconds", [0, -1, float("nan"), float("inf")])
def test_invalid_timeout_is_rejected(seconds):
    with pytest.raises(ValueError):
        EmergencySettings(timeout_seconds=seconds)


def test_full_queue_rejects_new_vehicles_but_accepts_repeats():
    queue = EmergencyQueue(EmergencySettings(max_requests=1))
    queue.add(FIRST)

    assert not queue.add(FIRST)
    with pytest.raises(EmergencyQueueFullError):
        queue.add(SECOND)


def test_queue_size_must_be_positive():
    with pytest.raises(ValueError):
        EmergencySettings(max_requests=0)


def test_defaults_and_shortest_timeout():
    assert EmergencySettings() == EmergencySettings(60, 20)
    assert EmergencySettings(timeout_seconds=0.5).timeout_seconds == 0.5
