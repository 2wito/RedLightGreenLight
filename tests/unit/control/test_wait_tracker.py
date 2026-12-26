from traffic_controller.domains.control.wait_tracker import WaitTracker
from traffic_controller.shared.movements import Approach, Movement, Turn

NORTH_THROUGH = Movement(Approach.NORTH, Turn.THROUGH)
EAST_THROUGH = Movement(Approach.EAST, Turn.THROUGH)


def test_wait_counts_from_start_and_resets_on_green():
    tracker = WaitTracker(now=100)
    tracker.mark_green({NORTH_THROUGH}, now=130)

    demand = tracker.build_demand({NORTH_THROUGH: 3, EAST_THROUGH: 5}, now=140)

    assert demand[NORTH_THROUGH].seconds_since_green == 10
    assert demand[EAST_THROUGH].seconds_since_green == 40
    assert demand[EAST_THROUGH].vehicles == 5
