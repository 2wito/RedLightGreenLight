import pytest

from traffic_controller.domains.intersection.conflicts import find_conflicts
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


def test_every_phase_is_defined():
    assert set(PHASE_MOVEMENTS) == set(Phase)


@pytest.mark.parametrize("phase", Phase)
def test_phase_has_movements_and_no_conflicts(phase):
    assert PHASE_MOVEMENTS[phase]
    assert find_conflicts(PHASE_MOVEMENTS[phase]) == ()


def test_every_movement_is_served():
    assert set().union(*PHASE_MOVEMENTS.values()) == set(ALL_MOVEMENTS)


def test_ns_through_contains_through_and_right_from_both_sides():
    assert PHASE_MOVEMENTS[Phase.NS_THROUGH] == {
        Movement(Approach.NORTH, Turn.THROUGH),
        Movement(Approach.NORTH, Turn.RIGHT),
        Movement(Approach.SOUTH, Turn.THROUGH),
        Movement(Approach.SOUTH, Turn.RIGHT),
    }


def test_phase_definitions_cannot_be_changed():
    with pytest.raises(TypeError):
        PHASE_MOVEMENTS[Phase.NS_LEFT] = frozenset()
