import pytest

from traffic_controller.domains.intersection.phases import (
    PHASE_MOVEMENTS,
    Phase,
)
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.shared.movements import Approach, Movement, Turn

NORTH_THROUGH = Movement(Approach.NORTH, Turn.THROUGH)
SOUTH_LEFT = Movement(Approach.SOUTH, Turn.LEFT)


@pytest.mark.parametrize("phase", Phase)
def test_legal_phase_is_approved_unchanged(phase):
    verdict = SafetyGuard().check(PHASE_MOVEMENTS[phase])

    assert verdict.is_safe
    assert verdict.allowed == PHASE_MOVEMENTS[phase]


def test_conflicting_movements_become_all_red():
    verdict = SafetyGuard().check({NORTH_THROUGH, SOUTH_LEFT})

    assert not verdict.is_safe
    assert verdict.allowed == frozenset()
    assert set(verdict.conflicts[0]) == {NORTH_THROUGH, SOUTH_LEFT}


def test_all_red_is_safe():
    verdict = SafetyGuard().check(set())

    assert verdict.is_safe
    assert verdict.allowed == frozenset()
