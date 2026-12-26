"""The street must stay safe when the lights stop responding for a while."""

import random

import pytest

from traffic_controller.api.runner import ControlLoop
from traffic_controller.domains.alerts.center import AlertCenter
from traffic_controller.domains.alerts.models import StallSettings
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.models import Light, SignalTimings
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.conflicts import are_conflicting
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.shared.movements import ALL_MOVEMENTS

TIMINGS = SignalTimings()
AFTER_YELLOW = TIMINGS.all_red_seconds
AFTER_GREEN = TIMINGS.yellow_seconds + TIMINGS.all_red_seconds


class FakeClock:
    time = 0.0

    def now(self):
        return self.time


class RandomTraffic:
    def __init__(self, rng):
        self._rng = rng

    def read(self, now):
        return {m: self._rng.choice((0, 3, 20)) for m in ALL_MOVEMENTS}

    def outage_seconds(self, now):
        return None


class FlakyStreet:
    """Keeps showing the last lights it received when a command is lost."""

    def __init__(self, rng, clock):
        self._rng = rng
        self._clock = clock
        self._closed = {}
        self.lights = {movement: Light.RED for movement in ALL_MOVEMENTS}
        self.opened = 0

    def apply(self, frame):
        if self._rng.random() < 0.08:
            raise ConnectionError("lights are not responding")
        now = self._clock.now()
        for movement, light in frame.lights.items():
            before = self.lights[movement]
            if light is Light.RED and before is not Light.RED:
                needed = AFTER_YELLOW if before is Light.YELLOW else AFTER_GREEN
                self._closed[movement] = now + needed
        for movement, light in frame.lights.items():
            if light is not Light.RED and self.lights[movement] is Light.RED:
                self._check_clear(movement, now)
        self.lights = dict(frame.lights)

    def _check_clear(self, opening, now):
        self.opened += 1
        for movement, clear_at in self._closed.items():
            if are_conflicting(opening, movement):
                assert now >= clear_at, f"{opening} opened too early"


@pytest.mark.parametrize("seed", range(8))
def test_lost_commands_never_shorten_the_clearance(seed):
    rng = random.Random(seed)
    clock = FakeClock()
    street = FlakyStreet(rng, clock)
    controller = TrafficController(street, SafetyGuard(), ControlSettings(), 0)
    failures = []
    original = street.apply

    def apply(frame):
        try:
            original(frame)
        except AssertionError as error:
            failures.append(str(error))  # the loop would swallow it

    street.apply = apply
    loop = ControlLoop(
        controller, RandomTraffic(rng), AlertCenter(StallSettings()), clock, 1
    )

    for _ in range(1500):
        loop.step()
        clock.time += 1

    assert failures == []
    assert street.opened > 50
