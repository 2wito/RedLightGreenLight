import pytest

from traffic_controller.domains.sensing.models import (
    SensorReading,
    SensorSettings,
)
from traffic_controller.domains.sensing.validation import find_problem
from traffic_controller.shared.movements import ALL_MOVEMENTS

FIRST = ALL_MOVEMENTS[0]
COMPLETE = {movement: 0 for movement in ALL_MOVEMENTS}


def problem(vehicles):
    return find_problem(SensorReading(vehicles, 0), SensorSettings())


@pytest.mark.parametrize("count", [0, 5, 200])
def test_complete_reading_is_valid(count):
    assert problem({**COMPLETE, FIRST: count}) is None


@pytest.mark.parametrize("count", [-1, 201, 2.5, float("nan"), "3", None, True])
def test_impossible_count_is_a_problem(count):
    assert str(FIRST) in problem({**COMPLETE, FIRST: count})


def test_missing_movement_is_a_problem():
    vehicles = {m: 0 for m in ALL_MOVEMENTS if m != FIRST}

    assert str(FIRST) in problem(vehicles)


@pytest.mark.parametrize(
    "overrides",
    [
        {"timeout_seconds": 0},
        {"timeout_seconds": float("nan")},
        {"recovery_readings": 0},
        {"max_vehicles": 0},
    ],
)
def test_invalid_settings_are_rejected(overrides):
    with pytest.raises(ValueError):
        SensorSettings(**overrides)


def test_smallest_settings_are_accepted():
    SensorSettings(timeout_seconds=0.5, recovery_readings=1, max_vehicles=1)
