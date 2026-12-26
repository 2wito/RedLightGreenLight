"""An accident raises an alert, and ordinary traffic never does."""

import pytest

from traffic_controller.bootstrap import build_system
from traffic_controller.config import AppConfig
from traffic_controller.domains.alerts.models import AlertKind
from traffic_controller.domains.control.models import Light
from traffic_controller.shared.movements import Approach
from traffic_controller.simulation.profiles import PROFILES


class FakeClock:
    time = 0.0

    def now(self):
        return self.time


class Bench:
    def __init__(self, tmp_path, profile):
        self.clock = FakeClock()
        config = AppConfig(database_path=tmp_path / "missing" / "h", demo=True)
        self.system = build_system(config, self.clock)
        self.system.demo.select_profile(profile)
        self.system.demo._rng.seed(1)  # the same traffic in every run

    def run(self, seconds):
        """Every alert seen on the way, as (kind, approach)."""
        seen = set()
        for _ in range(seconds):
            self.clock.time += 1
            self.system.demo.step()
            self.system.loop.step()
            seen |= {
                (alert.kind, alert.movement and alert.movement.approach)
                for alert in self.system.loop.alerts.active
            }
        return seen


@pytest.mark.parametrize("profile", PROFILES)
def test_ordinary_traffic_never_raises_an_alert(tmp_path, profile):
    assert Bench(tmp_path, profile).run(3600) == set()


def test_blocked_approach_is_reported_and_then_cleared(tmp_path):
    bench = Bench(tmp_path, "balanced")
    bench.run(300)
    bench.system.demo.blocked_approach = Approach.NORTH

    # Two minutes are counted from the last vehicle, not from the accident,
    # but an alert always needs 20 seconds of green without movement.
    assert bench.run(20) == set()
    assert bench.run(500) == {(AlertKind.TRAFFIC_STALLED, Approach.NORTH)}

    bench.system.demo.blocked_approach = None
    bench.run(300)
    assert bench.run(300) == set()


def test_sensor_outage_is_reported_and_then_cleared(tmp_path):
    bench = Bench(tmp_path, "balanced")
    bench.run(60)
    bench.system.demo.sensors_connected = False

    assert bench.run(4) == set()
    assert bench.run(60) == {(AlertKind.SENSORS_LOST, None)}

    bench.system.demo.sensors_connected = True
    bench.run(3)
    assert bench.run(60) == set()


def green_seconds(bench, approach, seconds):
    total = 0
    for _ in range(seconds):
        bench.run(1)
        lights = bench.system.signals.current.lights
        total += any(
            light is Light.GREEN and movement.approach is approach
            for movement, light in lights.items()
        )
    return total


def waiting(street, blocked):
    """Waiting vehicles on the sides that are not blocked."""
    queues = street.queue_lengths()
    return sum(n for m, n in queues.items() if m.approach is not blocked)


def north_queue(bench):
    queues = bench.system.demo.smart.queue_lengths()
    return sum(n for m, n in queues.items() if m.approach is Approach.NORTH)


def test_blocked_approach_gets_little_green_until_it_moves_again(tmp_path):
    bench = Bench(tmp_path, "balanced")
    bench.run(300)
    bench.system.demo.blocked_approach = Approach.NORTH
    bench.run(400)  # by now the accident is known

    # Some green must stay, or nobody could tell that the road is clear.
    assert 20 < green_seconds(bench, Approach.NORTH, 900) < 450

    jam = north_queue(bench)
    bench.system.demo.blocked_approach = None
    bench.run(900)
    assert jam > 50
    assert north_queue(bench) < jam / 3


def test_other_sides_do_not_suffer_from_the_accident(tmp_path):
    bench = Bench(tmp_path, "balanced")
    bench.run(300)
    bench.system.demo.blocked_approach = Approach.NORTH
    bench.run(400)
    smart = fixed = 0
    for _ in range(900):
        bench.run(1)
        smart += waiting(bench.system.demo.smart, Approach.NORTH)
        fixed += waiting(bench.system.demo.fixed, Approach.NORTH)

    assert smart < fixed


def test_page_still_gets_the_real_queue_of_a_blocked_lane(tmp_path):
    bench = Bench(tmp_path, "balanced")
    bench.system.demo.blocked_approach = Approach.NORTH
    bench.run(900)

    assert bench.system.loop.vehicles == bench.system.demo.smart.queue_lengths()
