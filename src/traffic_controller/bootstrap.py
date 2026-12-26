"""The only place that decides which adapter stands behind each port."""

from collections.abc import Mapping
from dataclasses import dataclass

from traffic_controller.api.runner import ControlLoop
from traffic_controller.config import AppConfig
from traffic_controller.domains.alerts.center import AlertCenter
from traffic_controller.domains.control.adapters.in_memory_signals import (
    InMemorySignals,
)
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.models import Light
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.history.adapters.sqlite import (
    SqliteDecisionRepository,
)
from traffic_controller.domains.history.ports import DecisionRepository
from traffic_controller.domains.history.recorder import DecisionRecorder
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.domains.sensing.adapters.in_memory import (
    InMemorySensors,
)
from traffic_controller.domains.sensing.health import SensorMonitor
from traffic_controller.shared.clock import Clock
from traffic_controller.shared.movements import Movement
from traffic_controller.simulation.demo import DemoTraffic
from traffic_controller.simulation.demo_clock import DemoClock


@dataclass(frozen=True)
class System:
    clock: Clock
    sensors: InMemorySensors
    signals: InMemorySignals
    monitor: SensorMonitor
    controller: TrafficController
    history: DecisionRepository
    loop: ControlLoop
    demo: DemoTraffic | None


def build_system(config: AppConfig, clock: Clock) -> System:
    demo_clock = DemoClock(clock) if config.demo else None
    clock = demo_clock or clock  # only the demo may change the speed of time
    sensors = InMemorySensors()
    signals = InMemorySignals()
    history = SqliteDecisionRepository(config.database_path)
    monitor = SensorMonitor(sensors, config.sensors)
    controller = TrafficController(
        signals=signals,
        guard=SafetyGuard(),
        settings=config.control,
        now=clock.now(),
        listener=DecisionRecorder(history),
    )
    loop = ControlLoop(
        controller,
        monitor,
        AlertCenter(config.alerts),
        clock,
        config.tick_seconds,
    )
    demo = None
    if demo_clock:
        demo = _build_demo(sensors, signals, demo_clock, config.control)
    return System(
        clock, sensors, signals, monitor, controller, history, loop, demo
    )


def _build_demo(
    sensors: InMemorySensors,
    signals: InMemorySignals,
    clock: DemoClock,
    settings: ControlSettings,
) -> DemoTraffic:
    def current_lights() -> Mapping[Movement, Light]:
        return signals.current.lights if signals.current else {}

    return DemoTraffic(sensors.submit, current_lights, clock, settings)
