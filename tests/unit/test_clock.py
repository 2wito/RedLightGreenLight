import asyncio
import time

import pytest

from traffic_controller.shared.clock import SystemClock
from traffic_controller.simulation.demo_clock import DemoClock


class FakeClock:
    time = 100.0
    slept = None

    def now(self):
        return self.time

    async def sleep(self, seconds):
        self.slept = seconds


def test_normal_speed_follows_the_source():
    source = FakeClock()
    clock = DemoClock(source)
    source.time += 5

    assert clock.now() == 105


def test_changing_speed_never_makes_time_jump():
    source = FakeClock()
    clock = DemoClock(source)
    source.time += 5
    clock.speed = 10
    assert clock.now() == 105

    source.time += 2
    assert clock.now() == 125
    clock.speed = 1
    assert clock.now() == 125
    source.time += 1
    assert clock.now() == 126


def test_waiting_is_shorter_at_a_higher_speed():
    source = FakeClock()
    clock = DemoClock(source)
    clock.speed = 4

    asyncio.run(clock.sleep(2))

    assert source.slept == 0.5


@pytest.mark.parametrize("speed", [0, 11, -1])
def test_speed_has_limits(speed):
    with pytest.raises(ValueError):
        DemoClock(FakeClock()).speed = speed


def test_system_clock_really_waits():
    started = time.monotonic()
    asyncio.run(SystemClock().sleep(0.05))

    assert time.monotonic() - started >= 0.03
