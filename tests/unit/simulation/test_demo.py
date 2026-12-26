import pytest

from traffic_controller.domains.control.models import Light
from traffic_controller.shared.movements import ALL_MOVEMENTS
from traffic_controller.simulation.demo import MAX_QUEUE, DemoTraffic

RED = {movement: Light.RED for movement in ALL_MOVEMENTS}
GREEN = {movement: Light.GREEN for movement in ALL_MOVEMENTS}


class FakeClock:
    time = 0.0

    def now(self):
        return self.time


class Bench:
    def __init__(self):
        self.lights = RED
        self.readings = []
        self.clock = FakeClock()
        self.demo = DemoTraffic(
            self.readings.append, lambda: self.lights, self.clock, seed=1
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
