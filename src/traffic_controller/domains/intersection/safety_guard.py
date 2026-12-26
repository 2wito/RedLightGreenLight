"""Last check before any signal reaches the street."""

from collections.abc import Iterable
from dataclasses import dataclass

from traffic_controller.domains.intersection.conflicts import find_conflicts
from traffic_controller.shared.movements import Movement


@dataclass(frozen=True)
class SafetyVerdict:
    allowed: frozenset[Movement]
    conflicts: tuple[tuple[Movement, Movement], ...] = ()

    @property
    def is_safe(self) -> bool:
        return not self.conflicts


class SafetyGuard:
    """Approves movements as requested, or turns everything red."""

    def check(self, active: Iterable[Movement]) -> SafetyVerdict:
        """`active` is every movement that is currently green or yellow."""
        requested = frozenset(active)
        conflicts = find_conflicts(requested)
        if conflicts:
            return SafetyVerdict(allowed=frozenset(), conflicts=conflicts)
        return SafetyVerdict(allowed=requested)
