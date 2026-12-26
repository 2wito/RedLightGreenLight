"""Emergency vehicles that are waiting for, or using, the intersection."""

from dataclasses import dataclass
from math import isfinite

from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.shared.movements import Approach, Movement

_CLEARING_PHASES = {
    Approach.NORTH: Phase.N_ALL,
    Approach.SOUTH: Phase.S_ALL,
    Approach.EAST: Phase.E_ALL,
    Approach.WEST: Phase.W_ALL,
}


@dataclass(frozen=True)
class EmergencyRequest:
    vehicle_id: str
    movement: Movement


@dataclass(frozen=True)
class EmergencySettings:
    timeout_seconds: float = 60
    max_requests: int = 20

    def __post_init__(self) -> None:
        if self.max_requests < 1:
            raise ValueError("max_requests must be at least 1")
        if not isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("timeout must be a positive number")


def clearing_phase(movement: Movement) -> Phase:
    """Open the whole approach, so every lane around the vehicle can move."""
    return _CLEARING_PHASES[movement.approach]


class EmergencyQueueFullError(Exception):
    """More vehicles than one intersection could really have."""


class EmergencyQueue:
    """First reported, first served."""

    def __init__(self, settings: EmergencySettings) -> None:
        self._settings = settings
        self._requests: dict[str, EmergencyRequest] = {}
        self._active_id: str | None = None
        self._active_since = 0.0

    @property
    def requests(self) -> tuple[EmergencyRequest, ...]:
        return tuple(self._requests.values())

    def add(self, request: EmergencyRequest) -> bool:
        """False if this vehicle is already in the queue."""
        if request.vehicle_id in self._requests:
            return False
        if len(self._requests) >= self._settings.max_requests:
            raise EmergencyQueueFullError
        self._requests[request.vehicle_id] = request
        return True

    def clear(self, vehicle_id: str) -> bool:
        """False if this vehicle is not in the queue."""
        if vehicle_id == self._active_id:
            self._active_id = None
        return self._requests.pop(vehicle_id, None) is not None

    def active(self, now: float) -> EmergencyRequest | None:
        """The request to serve now. Its timeout starts when its turn comes."""
        if self._is_expired(now):
            self.clear(self._active_id)
        if self._active_id is None and self._requests:
            self._active_id = next(iter(self._requests))
            self._active_since = now
        return self._requests.get(self._active_id)

    def _is_expired(self, now: float) -> bool:
        return (
            self._active_id is not None
            and now - self._active_since >= self._settings.timeout_seconds
        )
