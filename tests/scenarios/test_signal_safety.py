"""Safety rules checked on the lights themselves, under random traffic."""

import random
from itertools import permutations

import pytest

from traffic_controller.domains.control.adapters.in_memory_signals import (
    InMemorySignals,
)
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.emergency import EmergencyRequest
from traffic_controller.domains.control.models import Light, SignalTimings
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.conflicts import are_conflicting
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.shared.movements import ALL_MOVEMENTS

ALLOWED_CHANGES = {
    (Light.RED, Light.GREEN),
    (Light.GREEN, Light.YELLOW),
    (Light.YELLOW, Light.RED),
}


def record_frames(seed):
    """Random queues, outages, emergencies and uneven or late ticks."""
    rng = random.Random(seed)
    now = 0.0
    controller = TrafficController(
        InMemorySignals(), SafetyGuard(), ControlSettings(), now
    )
    frames = []
    has_sensors = True
    for _ in range(3000):
        vehicles = {
            movement: rng.choice((0, 0, 1, 5, 30)) for movement in ALL_MOVEMENTS
        }
        if rng.random() < 0.02:
            has_sensors = not has_sensors
        if not has_sensors:
            vehicles = None
        vehicle_id = str(rng.randrange(3))
        if rng.random() < 0.03:
            movement = rng.choice(ALL_MOVEMENTS)
            controller.report_emergency(EmergencyRequest(vehicle_id, movement))
        if rng.random() < 0.03:
            controller.clear_emergency(vehicle_id)
        frames.append((now, controller.tick(vehicles, now).lights))
        now += rng.choice((0.25, 0.5, 1, 1, 6))
    return frames


@pytest.mark.parametrize("seed", range(5))
def test_lights_follow_the_safety_rules(seed):
    frames = record_frames(seed)
    timings = SignalTimings()
    minimum = {
        Light.GREEN: timings.min_green_seconds,
        Light.YELLOW: timings.yellow_seconds,
        Light.RED: 0,
    }
    changed_at = {movement: 0.0 for movement in ALL_MOVEMENTS}
    closed_at = {}
    greens = set()
    previous = frames[0][1]

    for now, lights in frames[1:]:
        for movement in ALL_MOVEMENTS:
            before, after = previous[movement], lights[movement]
            if before is after:
                continue
            assert (before, after) in ALLOWED_CHANGES
            assert now - changed_at[movement] >= minimum[before]
            changed_at[movement] = now
            if after is Light.RED:
                closed_at[movement] = now
            if after is Light.GREEN:
                greens.add(movement)

        for first, second in permutations(ALL_MOVEMENTS, 2):
            if not are_conflicting(first, second):
                continue
            if lights[first] is Light.RED:
                continue
            assert lights[second] is Light.RED
            if previous[first] is Light.RED and second in closed_at:
                clearance = now - closed_at[second]
                assert clearance >= timings.all_red_seconds
        previous = lights

    assert greens == set(ALL_MOVEMENTS)  # the run really exercised every light
