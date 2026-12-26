"""Keeps a blocked lane from taking green that nobody can use."""

from collections.abc import Collection, Mapping

from traffic_controller.shared.movements import Movement


def limit_stalled_queues(
    vehicles: Mapping[Movement, int], stalled: Collection[Movement]
) -> dict[Movement, int]:
    """Count a stalled queue as one vehicle.

    It still gets a short green now and then. That is how the first vehicle
    can leave, which shows that the lane is open again.
    """
    return {
        movement: min(count, 1) if movement in stalled else count
        for movement, count in vehicles.items()
    }
