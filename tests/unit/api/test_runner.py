import asyncio

import pytest

from traffic_controller.api.runner import ControlLoop
from traffic_controller.domains.alerts.center import AlertCenter
from traffic_controller.domains.alerts.models import (
    Alert,
    AlertKind,
    StallSettings,
)
from traffic_controller.domains.control.adapters.in_memory_signals import (
    InMemorySignals,
)
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.models import Light, Stage
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.domains.sensing.adapters.in_memory import (
    InMemorySensors,
)
from traffic_controller.domains.sensing.health import SensorMonitor
from traffic_controller.domains.sensing.models import SensorSettings
from traffic_controller.shared.clock import SystemClock


class FakeClock(SystemClock):
    def __init__(self):
        self.time = 0.0

    def now(self):
        return self.time


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def signals():
    return InMemorySignals()


@pytest.fixture
def loop(clock, signals):
    controller = TrafficController(
        signals, SafetyGuard(), ControlSettings(), now=-3
    )
    monitor = SensorMonitor(InMemorySensors(), SensorSettings())
    return ControlLoop(
        controller, monitor, AlertCenter(StallSettings()), clock, tick_seconds=1
    )


def run_steps(loop, clock, count):
    for _ in range(count):
        loop.step()
        clock.time += 1


def test_step_advances_the_lights(loop, clock, signals):
    run_steps(loop, clock, 3)

    assert signals.current.stage is Stage.GREEN


def test_unexpected_error_turns_everything_red_and_recovers(
    loop, clock, signals, monkeypatch
):
    def broken(*args):
        raise RuntimeError("unexpected bug")

    run_steps(loop, clock, 3)
    with monkeypatch.context() as patch:
        patch.setattr(TrafficController, "tick", broken)
        run_steps(loop, clock, 1)
        assert set(signals.current.lights.values()) == {Light.RED}

    run_steps(loop, clock, 1)
    assert signals.current.stage is Stage.ALL_RED
    run_steps(loop, clock, 5)
    assert signals.current.stage is Stage.GREEN


def test_step_survives_when_the_signals_cannot_be_reached(
    loop, clock, signals, monkeypatch
):
    def offline(frame):
        raise ConnectionError("no hardware")

    monkeypatch.setattr(signals, "apply", offline)

    run_steps(loop, clock, 3)
    assert not loop.is_alive()


def test_loop_is_alive_only_while_steps_succeed(loop, clock):
    clock.time = 1000
    assert not loop.is_alive()
    loop.step()
    assert loop.is_alive()
    clock.time += 5
    assert loop.is_alive()
    clock.time += 0.1
    assert not loop.is_alive()


def test_allowed_silence_grows_with_the_tick(loop, clock):
    slow = ControlLoop(
        loop._controller, loop._monitor, loop.alerts, clock, tick_seconds=3
    )
    slow.step()

    clock.time += 15
    assert slow.is_alive()


def test_run_keeps_stepping_until_cancelled(clock, loop):
    async def scenario():
        fast = ControlLoop(
            loop._controller, loop._monitor, loop.alerts, clock, 0.001
        )
        steps = 0
        original = fast.step

        def counting():
            nonlocal steps
            steps += 1
            original()

        fast.step = counting
        task = asyncio.create_task(fast.run())
        while steps < 3:
            await asyncio.sleep(0.001)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


def test_a_failure_in_the_alerts_does_not_touch_the_lights(
    loop, clock, signals, monkeypatch
):
    def broken(*args, **kwargs):
        raise RuntimeError("bug in the alerts")

    loop.alerts.active = (Alert(AlertKind.TRAFFIC_STALLED, 200),)
    monkeypatch.setattr(loop.alerts, "update", broken)
    run_steps(loop, clock, 3)

    assert loop.alerts.active == ()

    assert signals.current.stage is Stage.GREEN
    assert loop.is_alive()
