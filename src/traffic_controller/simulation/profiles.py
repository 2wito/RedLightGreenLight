"""Typical traffic loads, in vehicles per hour."""

from collections.abc import Mapping

from traffic_controller.shared.movements import Approach, Movement, Turn

Flows = Mapping[Movement, float]


def _flows(**by_approach: tuple[int, int, int]) -> dict[Movement, float]:
    """Vehicles per hour as (through, left, right) for each approach."""
    return {
        Movement(Approach(name), turn): flow
        for name, flows in by_approach.items()
        for turn, flow in zip(
            (Turn.THROUGH, Turn.LEFT, Turn.RIGHT), flows, strict=True
        )
    }


PROFILES: dict[str, Flows] = {
    "quiet": _flows(
        north=(60, 20, 20),
        south=(60, 20, 20),
        east=(60, 20, 20),
        west=(60, 20, 20),
    ),
    "balanced": _flows(
        north=(250, 100, 80),
        south=(250, 100, 80),
        east=(250, 100, 80),
        west=(250, 100, 80),
    ),
    "north-south rush": _flows(
        north=(500, 100, 100),
        south=(500, 100, 100),
        east=(150, 60, 60),
        west=(150, 60, 60),
    ),
    "one-sided rush": _flows(
        north=(500, 250, 150),
        south=(100, 40, 40),
        east=(100, 40, 40),
        west=(100, 40, 40),
    ),
    "overload": _flows(
        north=(600, 250, 150),
        south=(600, 250, 150),
        east=(600, 250, 150),
        west=(600, 250, 150),
    ),
}
