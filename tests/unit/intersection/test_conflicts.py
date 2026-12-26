from itertools import combinations

import pytest

from traffic_controller.domains.intersection.conflicts import (
    are_conflicting,
    find_conflicts,
)
from traffic_controller.shared.movements import (
    ALL_MOVEMENTS,
    Approach,
    Movement,
    Turn,
)

APPROACHES = {approach.value[0].upper(): approach for approach in Approach}
TURNS = {turn.value[0].upper(): turn for turn in Turn}


def movement(code: str) -> Movement:
    """'NT' is the vehicle arriving from the north, going through."""
    return Movement(APPROACHES[code[0]], TURNS[code[1]])


# Written out by hand, so the test does not repeat the production rule.
COMPATIBLE_CODES = """
    NT-NL NT-NR NL-NR  ST-SL ST-SR SL-SR
    ET-EL ET-ER EL-ER  WT-WL WT-WR WL-WR
    NT-ST NT-SR NR-ST NR-SR NL-SL
    ET-WT ET-WR ER-WT ER-WR EL-WL
""".split()
COMPATIBLE = {
    frozenset(movement(code) for code in pair.split("-"))
    for pair in COMPATIBLE_CODES
}
ALL_PAIRS = list(combinations(ALL_MOVEMENTS, 2))


def test_intersection_has_twelve_movements_and_66_pairs():
    assert len(set(ALL_MOVEMENTS)) == 12
    assert len(ALL_PAIRS) == 66


@pytest.mark.parametrize(("first", "second"), ALL_PAIRS, ids=str)
def test_every_pair_matches_the_safety_table(first, second):
    expected = frozenset({first, second}) not in COMPATIBLE

    assert are_conflicting(first, second) is expected
    assert are_conflicting(second, first) is expected


def test_north_through_conflicts_with_south_left():
    assert are_conflicting(movement("NT"), movement("SL"))


def test_find_conflicts_returns_only_the_conflicting_pairs():
    movements = {movement("NT"), movement("NR"), movement("SL")}

    assert set(map(frozenset, find_conflicts(movements))) == {
        frozenset({movement("NT"), movement("SL")}),
        frozenset({movement("NR"), movement("SL")}),
    }
