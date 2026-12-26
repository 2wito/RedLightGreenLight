import pytest

from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.green_time import (
    calculate_green_seconds,
)
from traffic_controller.domains.prioritization.models import (
    MovementDemand,
    PrioritySettings,
)
from traffic_controller.shared.movements import Approach, Movement, Turn

NORTH_THROUGH = Movement(Approach.NORTH, Turn.THROUGH)
SOUTH_THROUGH = Movement(Approach.SOUTH, Turn.THROUGH)
NORTH_LEFT = Movement(Approach.NORTH, Turn.LEFT)


@pytest.mark.parametrize(
    ("vehicles", "expected"),
    [(0, 7), (2, 7), (3, 8), (12, 26), (43, 88), (44, 90), (100, 90)],
)
def test_green_follows_the_queue_within_limits(vehicles, expected):
    demand = {NORTH_THROUGH: MovementDemand(vehicles, 0)}

    seconds = calculate_green_seconds(
        Phase.NS_THROUGH, demand, PrioritySettings()
    )

    assert seconds == expected


def test_only_the_longest_queue_in_the_phase_counts():
    demand = {
        NORTH_THROUGH: MovementDemand(12, 0),
        SOUTH_THROUGH: MovementDemand(9, 0),
        NORTH_LEFT: MovementDemand(20, 0),
    }

    seconds = calculate_green_seconds(
        Phase.NS_THROUGH, demand, PrioritySettings()
    )

    assert seconds == 26
