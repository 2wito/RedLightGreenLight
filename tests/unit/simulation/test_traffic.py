import pytest

from traffic_controller.domains.control.models import Light
from traffic_controller.shared.movements import ALL_MOVEMENTS
from traffic_controller.simulation.traffic import Road, generate_arrivals

LANE, OTHER = ALL_MOVEMENTS[:2]
RED = {movement: Light.RED for movement in ALL_MOVEMENTS}
OPEN = RED | {LANE: Light.GREEN}


def run_road(road, lights, start, end):
    for now in range(start, end + 1):
        road.admit(now)
        road.release(lights, now)


def test_arrivals_repeat_for_a_seed_and_match_the_flow():
    flows = {LANE: 600, OTHER: 0}

    arrivals = generate_arrivals(flows, seconds=36_000, seed=1)

    assert arrivals == generate_arrivals(flows, seconds=36_000, seed=1)
    assert arrivals != generate_arrivals(flows, seconds=36_000, seed=2)
    assert len(arrivals[LANE]) == pytest.approx(6000, rel=0.05)
    assert arrivals[LANE] == sorted(arrivals[LANE])
    assert arrivals[OTHER] == []


def test_nobody_leaves_on_red_or_yellow():
    road = Road({LANE: [0, 0]})

    run_road(road, RED, 0, 50)
    run_road(road, RED | {LANE: Light.YELLOW}, 51, 100)

    assert road.queue_lengths()[LANE] == 2
    assert road.finished_waits == []


def test_queue_leaves_one_by_one_after_the_startup_delay():
    road = Road({LANE: [0, 0, 0]})

    run_road(road, OPEN, 10, 20)

    # Green at t=10, 2s to start moving, then one vehicle every 2s.
    assert road.finished_waits == [12, 14, 16]


def test_startup_delay_applies_to_every_new_green():
    road = Road({LANE: [0, 0]})
    run_road(road, OPEN, 0, 2)
    run_road(road, RED, 3, 9)
    run_road(road, OPEN, 10, 12)

    assert road.finished_waits == [2, 12]


def test_vehicle_passes_an_open_empty_lane_without_waiting():
    road = Road({LANE: [30]})

    run_road(road, OPEN, 0, 40)

    assert road.finished_waits == [0]


def test_vehicles_still_queued_count_their_wait_so_far():
    road = Road({LANE: [5, 20]})
    run_road(road, RED, 0, 30)

    assert sorted(road.all_waits(now=30)) == [10, 25]
