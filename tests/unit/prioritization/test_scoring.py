import pytest

from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import (
    MovementDemand,
    PrioritySettings,
)
from traffic_controller.domains.prioritization.scoring import score_phase
from traffic_controller.shared.movements import Approach, Movement, Turn

NORTH_THROUGH = Movement(Approach.NORTH, Turn.THROUGH)
SOUTH_THROUGH = Movement(Approach.SOUTH, Turn.THROUGH)
NORTH_LEFT = Movement(Approach.NORTH, Turn.LEFT)
SETTINGS = PrioritySettings()


def test_no_demand_scores_zero():
    assert score_phase(Phase.NS_THROUGH, {}, SETTINGS) == 0


def test_score_sums_vehicles_weighted_by_waiting_time():
    demand = {
        NORTH_THROUGH: MovementDemand(10, 60),  # 10 * (1 + 1)
        SOUTH_THROUGH: MovementDemand(4, 30),  # 4 * (1 + 0.5)
    }

    assert score_phase(Phase.NS_THROUGH, demand, SETTINGS) == pytest.approx(26)


def test_movements_outside_the_phase_are_ignored():
    demand = {NORTH_LEFT: MovementDemand(10, 60)}

    assert score_phase(Phase.NS_THROUGH, demand, SETTINGS) == 0


def test_waiting_without_vehicles_adds_nothing():
    demand = {NORTH_THROUGH: MovementDemand(0, 500)}

    assert score_phase(Phase.NS_THROUGH, demand, SETTINGS) == 0
