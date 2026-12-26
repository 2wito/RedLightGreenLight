"""An emergency vehicle gets green quickly from any starting point."""

import pytest

from traffic_controller.domains.control.adapters.in_memory_signals import (
    InMemorySignals,
)
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.emergency import EmergencyRequest
from traffic_controller.domains.control.models import ControlMode, Light
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.shared.movements import ALL_MOVEMENTS

BUSY = {movement: 10 for movement in ALL_MOVEMENTS}
# Worst case: minimum green 7s + yellow 3s + all-red 2s, and one tick.
MAX_RESPONSE_SECONDS = 13


@pytest.mark.parametrize("vehicles", [BUSY, None], ids=["smart", "fixed"])
@pytest.mark.parametrize("movement", ALL_MOVEMENTS, ids=str)
def test_green_arrives_in_time_and_stays(movement, vehicles):
    for start in range(0, 150, 3):
        controller = TrafficController(
            InMemorySignals(), SafetyGuard(), ControlSettings(), now=0
        )
        for now in range(start):
            controller.tick(vehicles, now)
        controller.report_emergency(EmergencyRequest("ambulance", movement))

        lights = [
            controller.tick(vehicles, now).lights[movement]
            for now in range(start, start + 50)
        ]

        assert controller.mode is ControlMode.EMERGENCY
        assert set(lights[MAX_RESPONSE_SECONDS:]) == {Light.GREEN}
