"""Sensors stop and come back while the intersection keeps running."""

from traffic_controller.domains.control.adapters.in_memory_signals import (
    InMemorySignals,
)
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.models import (
    ControlMode,
    Stage,
)
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.domains.sensing.adapters.in_memory import (
    InMemorySensors,
)
from traffic_controller.domains.sensing.health import SensorMonitor
from traffic_controller.domains.sensing.models import (
    SensorReading,
    SensorSettings,
)
from traffic_controller.shared.movements import (
    ALL_MOVEMENTS,
    Approach,
    Movement,
    Turn,
)

NS_ONLY = {movement: 0 for movement in ALL_MOVEMENTS} | {
    Movement(Approach.NORTH, Turn.THROUGH): 5,
    Movement(Approach.SOUTH, Turn.THROUGH): 5,
}


def test_outage_switches_to_fixed_cycle_and_back():
    sensors = InMemorySensors()
    monitor = SensorMonitor(sensors, SensorSettings())
    controller = TrafficController(
        InMemorySignals(), SafetyGuard(), ControlSettings(), now=0
    )
    modes, phases = {}, {}
    for now in range(600):
        if not 200 <= now < 400:
            sensors.submit(SensorReading(NS_ONLY, now))
        frame = controller.tick(monitor.read(now), now)
        modes[now] = controller.mode
        phases[now] = frame.phase if frame.stage is Stage.GREEN else None

    assert modes[199] is ControlMode.SMART
    assert modes[203] is ControlMode.SMART  # last reading was at t=199
    assert modes[204] is ControlMode.FIXED
    assert {phases[now] for now in range(204, 400)} >= {
        Phase.NS_THROUGH,
        Phase.NS_LEFT,
        Phase.EW_THROUGH,
        Phase.EW_LEFT,
    }
    assert modes[401] is ControlMode.FIXED
    assert modes[599] is ControlMode.SMART
    assert phases[599] is Phase.NS_THROUGH
