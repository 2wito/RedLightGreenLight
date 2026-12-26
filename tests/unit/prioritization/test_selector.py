import pytest

from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import (
    MovementDemand,
    PrioritySettings,
    SelectionReason,
)
from traffic_controller.domains.prioritization.selector import select_phase
from traffic_controller.shared.movements import (
    ALL_MOVEMENTS,
    Approach,
    Movement,
    Turn,
)

NORTH_THROUGH = Movement(Approach.NORTH, Turn.THROUGH)
SOUTH_THROUGH = Movement(Approach.SOUTH, Turn.THROUGH)
NORTH_LEFT = Movement(Approach.NORTH, Turn.LEFT)
SOUTH_LEFT = Movement(Approach.SOUTH, Turn.LEFT)
EAST_THROUGH = Movement(Approach.EAST, Turn.THROUGH)
WEST_THROUGH = Movement(Approach.WEST, Turn.THROUGH)
WEST_LEFT = Movement(Approach.WEST, Turn.LEFT)


def select(demand, current=None):
    return select_phase(demand, current, PrioritySettings())


def test_busiest_phase_wins_and_gets_green_for_its_queue():
    selection = select(
        {
            NORTH_THROUGH: MovementDemand(12, 30),
            SOUTH_THROUGH: MovementDemand(9, 30),
            EAST_THROUGH: MovementDemand(3, 30),
        }
    )

    assert selection.phase is Phase.NS_THROUGH
    assert selection.green_seconds == 26
    assert selection.reason is SelectionReason.HIGHEST_SCORE


def test_one_sided_load_opens_the_whole_approach():
    selection = select(
        {
            NORTH_THROUGH: MovementDemand(8, 20),
            NORTH_LEFT: MovementDemand(8, 20),
            SOUTH_THROUGH: MovementDemand(1, 20),
        }
    )

    assert selection.phase is Phase.N_ALL


def test_longer_wait_wins_between_equal_queues():
    selection = select(
        {
            NORTH_THROUGH: MovementDemand(5, 10),
            SOUTH_THROUGH: MovementDemand(5, 10),
            EAST_THROUGH: MovementDemand(5, 60),
            WEST_THROUGH: MovementDemand(5, 60),
        }
    )

    assert selection.phase is Phase.EW_THROUGH


def test_overdue_vehicle_beats_a_heavy_queue():
    selection = select(
        {
            NORTH_THROUGH: MovementDemand(40, 60),
            WEST_LEFT: MovementDemand(1, 121),
        }
    )

    assert selection.phase in {Phase.EW_LEFT, Phase.W_ALL}
    assert selection.reason is SelectionReason.OVERDUE


def test_wait_exactly_at_the_limit_is_not_overdue():
    selection = select(
        {
            NORTH_THROUGH: MovementDemand(40, 60),
            WEST_LEFT: MovementDemand(1, 120),
        }
    )

    assert selection.phase is Phase.NS_THROUGH


def test_longest_waiting_overdue_movement_goes_first():
    selection = select(
        {
            NORTH_THROUGH: MovementDemand(30, 130),
            SOUTH_THROUGH: MovementDemand(30, 130),
            EAST_THROUGH: MovementDemand(1, 150),
            WEST_THROUGH: MovementDemand(1, 10),
        }
    )

    assert selection.phase is Phase.EW_THROUGH


def test_overdue_movement_uses_its_most_useful_phase():
    selection = select(
        {
            WEST_LEFT: MovementDemand(1, 130),
            WEST_THROUGH: MovementDemand(10, 20),
        }
    )

    assert selection.phase is Phase.W_ALL


def test_empty_lane_is_never_overdue():
    selection = select(
        {
            WEST_LEFT: MovementDemand(0, 999),
            NORTH_THROUGH: MovementDemand(2, 5),
            SOUTH_THROUGH: MovementDemand(2, 5),
        }
    )

    assert selection.phase is Phase.NS_THROUGH


@pytest.mark.parametrize("current", [Phase.EW_THROUGH, Phase.E_ALL])
def test_tie_keeps_the_current_phase(current):
    demand = {EAST_THROUGH: MovementDemand(5, 10)}

    assert select(demand, current).phase is current


def test_tie_without_a_current_phase_is_deterministic():
    demand = {movement: MovementDemand(5, 10) for movement in ALL_MOVEMENTS}
    reversed_demand = dict(reversed(demand.items()))

    assert select(demand).phase is Phase.NS_THROUGH
    assert select(reversed_demand).phase is Phase.NS_THROUGH


@pytest.mark.parametrize(
    ("current", "expected"),
    [(Phase.W_ALL, Phase.W_ALL), (None, Phase.NS_THROUGH)],
)
def test_empty_intersection_keeps_the_current_phase(current, expected):
    selection = select({}, current)

    assert selection.phase is expected
    assert selection.green_seconds == 7
    assert selection.reason is SelectionReason.NO_DEMAND
