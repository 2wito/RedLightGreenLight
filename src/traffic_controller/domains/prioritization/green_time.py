"""How long a phase should stay green."""

from collections.abc import Mapping

from traffic_controller.domains.intersection.phases import (
    PHASE_MOVEMENTS,
    Phase,
)
from traffic_controller.domains.prioritization.models import (
    MovementDemand,
    PrioritySettings,
)
from traffic_controller.shared.movements import Movement


def calculate_green_seconds(
    phase: Phase,
    demand: Mapping[Movement, MovementDemand],
    settings: PrioritySettings,
) -> float:
    """Lanes empty in parallel, so the longest queue sets the time."""
    longest_queue = max(
        (
            demand[movement].vehicles
            for movement in PHASE_MOVEMENTS[phase]
            if movement in demand
        ),
        default=0,
    )
    needed = (
        settings.startup_seconds + longest_queue * settings.seconds_per_vehicle
    )
    return min(
        max(needed, settings.min_green_seconds), settings.max_green_seconds
    )
