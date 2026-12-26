"""Groups of movements that receive green together."""

from enum import Enum
from types import MappingProxyType

from traffic_controller.shared.movements import Approach, Movement, Turn


class Phase(Enum):
    NS_THROUGH = "ns_through"
    NS_LEFT = "ns_left"
    EW_THROUGH = "ew_through"
    EW_LEFT = "ew_left"
    N_ALL = "n_all"
    S_ALL = "s_all"
    E_ALL = "e_all"
    W_ALL = "w_all"


def _movements(
    approaches: tuple[Approach, ...], turns: tuple[Turn, ...]
) -> frozenset[Movement]:
    return frozenset(
        Movement(approach, turn) for approach in approaches for turn in turns
    )


_NS = (Approach.NORTH, Approach.SOUTH)
_EW = (Approach.EAST, Approach.WEST)
_THROUGH_AND_RIGHT = (Turn.THROUGH, Turn.RIGHT)
_LEFT = (Turn.LEFT,)
_ALL_TURNS = tuple(Turn)

PHASE_MOVEMENTS = MappingProxyType(
    {
        Phase.NS_THROUGH: _movements(_NS, _THROUGH_AND_RIGHT),
        Phase.NS_LEFT: _movements(_NS, _LEFT),
        Phase.EW_THROUGH: _movements(_EW, _THROUGH_AND_RIGHT),
        Phase.EW_LEFT: _movements(_EW, _LEFT),
        Phase.N_ALL: _movements((Approach.NORTH,), _ALL_TURNS),
        Phase.S_ALL: _movements((Approach.SOUTH,), _ALL_TURNS),
        Phase.E_ALL: _movements((Approach.EAST,), _ALL_TURNS),
        Phase.W_ALL: _movements((Approach.WEST,), _ALL_TURNS),
    }
)
