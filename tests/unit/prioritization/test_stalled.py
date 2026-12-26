from traffic_controller.domains.prioritization.stalled import (
    limit_stalled_queues,
)
from traffic_controller.shared.movements import ALL_MOVEMENTS

STALLED, MOVING, EMPTY = ALL_MOVEMENTS[:3]


def test_stalled_queue_counts_as_one_vehicle():
    vehicles = {STALLED: 30, MOVING: 8, EMPTY: 0}

    limited = limit_stalled_queues(vehicles, {STALLED, EMPTY})

    assert limited == {STALLED: 1, MOVING: 8, EMPTY: 0}
    assert vehicles[STALLED] == 30  # the real count is still shown


def test_nothing_changes_without_a_stall():
    assert limit_stalled_queues({MOVING: 8}, set()) == {MOVING: 8}
