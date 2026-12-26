"""How urgently a phase needs green."""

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


def score_phase(
    phase: Phase,
    demand: Mapping[Movement, MovementDemand],
    settings: PrioritySettings,
) -> float:
    # Sorted, so equal phases get exactly equal floating point sums.
    return sum(
        sorted(
            score_movement(demand[movement], settings)
            for movement in PHASE_MOVEMENTS[phase]
            if movement in demand
        )
    )


def score_movement(
    demand: MovementDemand, settings: PrioritySettings
) -> float:
    """Vehicles count for more the longer they have been waiting."""
    wait_factor = demand.seconds_since_green / settings.wait_scale_seconds
    return demand.vehicles * (1 + wait_factor)
