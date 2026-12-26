import asyncio

import pytest

from traffic_controller.domains.control.models import Light
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.shared.clock import SystemClock
from traffic_controller.shared.movements import ALL_MOVEMENTS, Approach
from traffic_controller.simulation.demo import MAX_QUEUE, DemoTraffic
from traffic_controller.simulation.demo_clock import DemoClock
from traffic_controller.simulation.street import Street, StreetStats

RED = {movement: Light.RED for movement in ALL_MOVEMENTS}
GREEN = {movement: Light.GREEN for movement in ALL_MOVEMENTS}


class FakeClock(SystemClock):
    time = 0.0

    def now(self):
        return self.time


class Bench:
    def __init__(self):
        self.lights = RED
        self.readings = []
        self.clock = FakeClock()
        self.demo = DemoTraffic(
            self.readings.append,
            lambda: self.lights,
            DemoClock(self.clock),
            ControlSettings(),
            seed=1,
        )

    def run(self, seconds):
        for _ in range(seconds):
            self.clock.time += 1
            self.demo.step()

    def queued(self):
        return sum(self.readings[-1].vehicles.values())


@pytest.fixture
def bench():
    return Bench()


def test_a_full_reading_is_sent_every_step(bench):
    bench.run(3)

    assert [reading.received_at for reading in bench.readings] == [1, 2, 3]
    assert set(bench.readings[0].vehicles) == set(ALL_MOVEMENTS)


def test_queues_grow_on_red_and_drain_on_green(bench):
    bench.run(120)
    before = bench.queued()
    bench.lights = GREEN
    bench.run(120)

    assert before > 20
    assert bench.queued() < before / 2


def test_disconnected_sensors_send_nothing_but_traffic_goes_on(bench):
    bench.run(10)
    before = bench.queued()
    bench.demo.sensors_connected = False
    bench.run(60)
    assert len(bench.readings) == 10

    bench.demo.sensors_connected = True
    bench.run(1)
    assert bench.queued() > before


def test_heavier_profile_brings_more_vehicles(bench):
    quiet = Bench()
    quiet.demo.select_profile("quiet")
    bench.demo.select_profile("overload")
    quiet.run(120)
    bench.run(120)

    assert bench.queued() > 3 * quiet.queued()


def test_unknown_profile_is_rejected(bench):
    with pytest.raises(ValueError):
        bench.demo.select_profile("flying cars")


def test_queues_stay_below_the_sensor_limit(bench):
    bench.demo.select_profile("overload")
    bench.run(3600)

    assert max(bench.readings[-1].vehicles.values()) == MAX_QUEUE


def test_arrivals_match_the_profile(bench):
    bench.demo.select_profile("quiet")  # 400 vehicles an hour in total
    bench.run(600)

    assert 45 < bench.queued() < 90


def test_run_keeps_going_after_a_failed_step(bench, monkeypatch):
    monkeypatch.setattr("traffic_controller.simulation.demo._STEP_SECONDS", 0)
    steps = []

    def step():
        steps.append(1)
        if len(steps) == 1:
            raise RuntimeError("one bad step")

    async def scenario():
        bench.demo.step = step
        task = asyncio.create_task(bench.demo.run())
        while len(steps) < 3:
            await asyncio.sleep(0)
        task.cancel()

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


def test_a_long_demo_does_not_fill_the_memory(bench):
    bench.lights = GREEN
    bench.run(600)

    assert bench.demo.smart._road.finished_waits == []
    assert bench.demo.fixed._road.finished_waits == []


def total(street):
    return street.stats(0).passed + street.stats(0).waiting


def test_both_intersections_get_exactly_the_same_vehicles(bench):
    bench.demo.select_profile("overload")  # fills the streets on red
    bench.run(3000)

    assert total(bench.demo.smart) == total(bench.demo.fixed) > 500


def test_fixed_intersection_runs_its_own_cycle(bench):
    phases = set()
    for _ in range(100):
        bench.run(1)
        phases.add(bench.demo.fixed_frame.phase)

    assert {Phase.NS_THROUGH, Phase.NS_LEFT, Phase.EW_THROUGH} <= phases


def test_stats_count_waiting_and_passed_vehicles():
    street = Street()
    lane = ALL_MOVEMENTS[0]
    street.add_vehicle(lane, 0)
    street.add_vehicle(lane, 0)
    for now in range(4):
        street.step(GREEN, now)  # the first leaves at t=2, the second at t=4

    assert street.stats(10) == StreetStats(waiting=1, passed=1, average_wait=6)


def test_empty_street_has_no_average():
    assert Street().stats(5) == StreetStats(0, 0, 0)


def test_changing_the_load_starts_the_stats_again(bench):
    bench.lights = GREEN
    bench.run(300)
    assert bench.demo.smart.stats(300).passed > 0

    bench.demo.select_profile("balanced")  # not a change
    assert bench.demo.smart.stats(300).passed > 0
    bench.demo.select_profile("quiet")
    assert bench.demo.smart.stats(300).passed == 0
    assert bench.demo.fixed.stats(300).passed == 0


def test_blocked_approach_does_not_move_even_on_green(bench):
    bench.lights = GREEN
    bench.demo.blocked_approach = Approach.NORTH
    bench.run(300)

    vehicles = bench.readings[-1].vehicles
    north = sum(n for m, n in vehicles.items() if m.approach is Approach.NORTH)
    assert north > 20
    assert bench.queued() - north < 10


def test_fixed_intersection_really_serves_its_vehicles(bench):
    bench.run(900)
    stats = bench.demo.fixed.stats(bench.clock.now())

    # Balanced traffic is within its capacity, so most vehicles get through.
    assert stats.passed > 5 * stats.waiting


def test_added_vehicles_join_both_intersections_on_that_side(bench):
    assert bench.demo.add_vehicles(Approach.EAST, 10) == 10

    for street in (bench.demo.smart, bench.demo.fixed):
        queues = street.queue_lengths()
        assert sum(queues.values()) == 10
        assert {m.approach for m, n in queues.items() if n} == {Approach.EAST}


def test_a_full_side_takes_no_more_vehicles(bench):
    added = sum(bench.demo.add_vehicles(Approach.EAST, 20) for _ in range(50))
    queues = bench.demo.smart.queue_lengths()

    assert added == sum(queues.values()) < 1000
    assert max(queues.values()) == MAX_QUEUE


def test_departures_are_counted_per_lane_and_never_reset():
    street = Street()
    lane = ALL_MOVEMENTS[0]
    street.add_vehicle(lane, 0)
    for now in range(4):
        street.step(GREEN, now)
    street.reset_stats()

    assert street.departures[lane] == 1
    assert sum(street.departures.values()) == 1
