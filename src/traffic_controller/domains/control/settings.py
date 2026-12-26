"""All the settings of the controller in one place."""

from dataclasses import dataclass

from traffic_controller.domains.control.emergency import EmergencySettings
from traffic_controller.domains.control.fixed_cycle import FixedCycleSettings
from traffic_controller.domains.control.models import SignalTimings
from traffic_controller.domains.prioritization.models import PrioritySettings


@dataclass(frozen=True)
class ControlSettings:
    timings: SignalTimings = SignalTimings()
    priority: PrioritySettings = PrioritySettings()
    fixed: FixedCycleSettings = FixedCycleSettings()
    emergency: EmergencySettings = EmergencySettings()
