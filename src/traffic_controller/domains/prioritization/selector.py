"""Chooses which phase is served next, and for how long."""

from collections.abc import Iterable, Mapping

from traffic_controller.domains.intersection.phases import (
    PHASE_MOVEMENTS,
    Phase,
)
from traffic_controller.domains.prioritization.green_time import (
    calculate_green_seconds,
)
from traffic_controller.domains.prioritization.models import (
    MovementDemand,
    PhaseSelection,
    PrioritySettings,
    SelectionReason,
)
from traffic_controller.domains.prioritization.scoring import score_phase
from traffic_controller.shared.movements import Movement

Demand = Mapping[Movement, MovementDemand]

_DEFAULT_PHASE = Phase.NS_THROUGH


def select_phase(
    demand: Demand, current: Phase | None, settings: PrioritySettings
) -> PhaseSelection:
    phase, reason = _choose(demand, current, settings)
    green_seconds = calculate_green_seconds(phase, demand, settings)
    return PhaseSelection(phase, green_seconds, reason)


def _choose(
    demand: Demand, current: Phase | None, settings: PrioritySettings
) -> tuple[Phase, SelectionReason]:
    if not any(item.vehicles for item in demand.values()):
        return current or _DEFAULT_PHASE, SelectionReason.NO_DEMAND

    overdue = _longest_overdue(demand, settings)
    if overdue is not None:
        serving = [p for p in Phase if overdue in PHASE_MOVEMENTS[p]]
        phase = _highest_score(serving, demand, current, settings)
        return phase, SelectionReason.OVERDUE

    phase = _highest_score(Phase, demand, current, settings)
    return phase, SelectionReason.HIGHEST_SCORE


def _longest_overdue(
    demand: Demand, settings: PrioritySettings
) -> Movement | None:
    overdue = [
        movement
        for movement, item in demand.items()
        if item.vehicles and item.seconds_since_green > settings.max_wait_seconds
    ]
    return max(
        overdue,
        key=lambda movement: (
            demand[movement].seconds_since_green,
            demand[movement].vehicles,
            str(movement),  # keeps the result independent of input order
        ),
        default=None,
    )


def _highest_score(
    phases: Iterable[Phase],
    demand: Demand,
    current: Phase | None,
    settings: PrioritySettings,
) -> Phase:
    """On a tie, stay on the current phase and save a yellow and all-red."""
    return max(
        phases,
        key=lambda phase: (
            score_phase(phase, demand, settings),
            phase is current,
        ),
    )
