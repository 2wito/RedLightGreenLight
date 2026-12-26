"""A plain repeating cycle, used when smart control is not possible."""

from dataclasses import dataclass
from math import isfinite

from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import (
    PhaseSelection,
    SelectionReason,
)

_NEXT_PHASE = {
    None: Phase.NS_THROUGH,
    Phase.NS_THROUGH: Phase.NS_LEFT,
    Phase.NS_LEFT: Phase.EW_THROUGH,
    Phase.EW_THROUGH: Phase.EW_LEFT,
    Phase.EW_LEFT: Phase.NS_THROUGH,
    # Smart control may stop on a one-sided phase: serve the crossing road.
    Phase.N_ALL: Phase.EW_THROUGH,
    Phase.S_ALL: Phase.EW_THROUGH,
    Phase.E_ALL: Phase.NS_THROUGH,
    Phase.W_ALL: Phase.NS_THROUGH,
}
_LEFT_PHASES = {Phase.NS_LEFT, Phase.EW_LEFT}


@dataclass(frozen=True)
class FixedCycleSettings:
    through_green_seconds: float = 20
    left_green_seconds: float = 10

    def __post_init__(self) -> None:
        if not all(isfinite(v) and v > 0 for v in vars(self).values()):
            raise ValueError("green times must be positive numbers")


def next_fixed_phase(
    current: Phase | None, settings: FixedCycleSettings
) -> PhaseSelection:
    phase = _NEXT_PHASE[current]
    green_seconds = (
        settings.left_green_seconds
        if phase in _LEFT_PHASES
        else settings.through_green_seconds
    )
    return PhaseSelection(phase, green_seconds, SelectionReason.FIXED_CYCLE)
