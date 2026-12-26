"""Which movements must never have right of way together."""

from collections.abc import Iterable
from itertools import combinations

from traffic_controller.shared.movements import Movement, Turn


def are_conflicting(first: Movement, second: Movement) -> bool:
    if first.approach == second.approach:
        return False
    if first.approach.opposite == second.approach:
        return _opposite_approaches_conflict(first.turn, second.turn)
    # Some crossing pairs (such as two right turns) never meet, but no phase
    # needs them, so all crossing traffic is blocked to keep the rule simple.
    return True


def find_conflicts(
    movements: Iterable[Movement],
) -> tuple[tuple[Movement, Movement], ...]:
    pairs = combinations(set(movements), 2)
    return tuple(pair for pair in pairs if are_conflicting(*pair))


def _opposite_approaches_conflict(first: Turn, second: Turn) -> bool:
    """A left turn cuts across oncoming traffic, unless both turn left."""
    return (first is Turn.LEFT) != (second is Turn.LEFT)
