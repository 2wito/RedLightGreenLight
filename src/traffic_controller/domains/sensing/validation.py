"""Checks that a reading is complete and physically possible."""

from traffic_controller.domains.sensing.models import (
    SensorReading,
    SensorSettings,
)
from traffic_controller.shared.movements import ALL_MOVEMENTS


def find_problem(
    reading: SensorReading, settings: SensorSettings
) -> str | None:
    """Describe the first problem, or return None for a valid reading."""
    for movement in ALL_MOVEMENTS:
        if movement not in reading.vehicles:
            return f"{movement} is missing"
        count = reading.vehicles[movement]
        if not _is_possible(count, settings.max_vehicles):
            return f"{movement} has an impossible count: {count!r}"
    return None


def _is_possible(count: object, maximum: int) -> bool:
    # bool is a kind of int in Python, so the exact type is checked.
    return type(count) is int and 0 <= count <= maximum
