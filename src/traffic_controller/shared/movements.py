"""Vocabulary shared by all domains: where vehicles come from and go."""

from dataclasses import dataclass
from enum import Enum


class Approach(Enum):
    """The side a vehicle arrives from, not the direction it is heading."""

    NORTH = "north"
    EAST = "east"
    SOUTH = "south"
    WEST = "west"

    @property
    def opposite(self) -> "Approach":
        return _OPPOSITES[self]


class Turn(Enum):
    THROUGH = "through"
    LEFT = "left"
    RIGHT = "right"


@dataclass(frozen=True)
class Movement:
    approach: Approach
    turn: Turn

    def __str__(self) -> str:
        return f"{self.approach.value}-{self.turn.value}"


_OPPOSITES = {
    Approach.NORTH: Approach.SOUTH,
    Approach.SOUTH: Approach.NORTH,
    Approach.EAST: Approach.WEST,
    Approach.WEST: Approach.EAST,
}

ALL_MOVEMENTS = tuple(
    Movement(approach, turn) for approach in Approach for turn in Turn
)
