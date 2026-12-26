"""The JSON format of the API, and its translation to domain objects."""

from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from traffic_controller.domains.alerts.models import Alert, AlertKind
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.emergency import EmergencyRequest
from traffic_controller.domains.control.models import (
    ControlMode,
    Light,
    SignalFrame,
    Stage,
)
from traffic_controller.domains.history.models import DecisionRecord
from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import SelectionReason
from traffic_controller.shared.movements import (
    ALL_MOVEMENTS,
    Approach,
    Movement,
    Turn,
)
from traffic_controller.simulation.demo_clock import MAX_SPEED
from traffic_controller.simulation.street import Street

VehicleCount = Annotated[int, Field(ge=0, strict=True)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ApproachVehicles(StrictModel):
    through: VehicleCount
    left: VehicleCount
    right: VehicleCount


class Vehicles(StrictModel):
    """Waiting vehicles, by the side they arrive from."""

    north: ApproachVehicles
    east: ApproachVehicles
    south: ApproachVehicles
    west: ApproachVehicles

    def to_domain(self) -> dict[Movement, int]:
        counts = self.model_dump()
        return {
            movement: counts[movement.approach.value][movement.turn.value]
            for movement in ALL_MOVEMENTS
        }

    @classmethod
    def from_domain(cls, vehicles: Mapping[Movement, int]) -> "Vehicles":
        return cls.model_validate(_by_approach(vehicles))


class Emergency(StrictModel):
    # Only characters that are safe in the address of the DELETE request.
    vehicle_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    approach: Approach
    turn: Turn

    def to_domain(self) -> EmergencyRequest:
        return EmergencyRequest(
            self.vehicle_id, Movement(self.approach, self.turn)
        )

    @classmethod
    def from_domain(cls, request: EmergencyRequest) -> "Emergency":
        return cls(
            vehicle_id=request.vehicle_id,
            approach=request.movement.approach,
            turn=request.movement.turn,
        )


class ApproachLights(BaseModel):
    through: Light
    left: Light
    right: Light


class Lights(BaseModel):
    north: ApproachLights
    east: ApproachLights
    south: ApproachLights
    west: ApproachLights

    @classmethod
    def from_domain(cls, lights: Mapping[Movement, Light]) -> "Lights":
        return cls.model_validate(_by_approach(lights))


class Intersection(BaseModel):
    """What one intersection shows, and who is waiting there."""

    stage: Stage
    phase: Phase | None
    next_phase: Phase | None
    stage_seconds: float
    lights: Lights
    vehicles: Vehicles | None = Field(
        description="Null when there is no trusted sensor data"
    )
    loads: dict[Approach, float] | None = Field(
        description="How urgently each side needs green"
    )

    @classmethod
    def from_domain(
        cls,
        controller: TrafficController,
        frame: SignalFrame,
        vehicles: Mapping[Movement, int] | None,
        now: float,
    ) -> "Intersection":
        return cls(
            stage=frame.stage,
            phase=frame.phase,
            next_phase=controller.next_phase,
            stage_seconds=controller.stage_seconds(now),
            lights=Lights.from_domain(frame.lights),
            vehicles=None if vehicles is None else Vehicles.from_domain(vehicles),
            loads=None if vehicles is None else _load_by_side(
                controller.load(vehicles, now)
            ),
        )


class AlertOut(BaseModel):
    kind: AlertKind
    seconds: float
    approach: Approach | None
    turn: Turn | None

    @classmethod
    def from_domain(cls, alert: Alert) -> "AlertOut":
        movement = alert.movement
        return cls(
            kind=alert.kind,
            seconds=alert.seconds,
            approach=movement and movement.approach,
            turn=movement and movement.turn,
        )


class State(Intersection):
    mode: ControlMode
    alerts: list[AlertOut]
    emergencies: list[Emergency]


class DecisionOut(BaseModel):
    decided_at: datetime
    phase: Phase
    green_seconds: float
    mode: ControlMode
    reason: SelectionReason

    @classmethod
    def from_domain(cls, record: DecisionRecord) -> "DecisionOut":
        return cls(decided_at=record.decided_at, **vars(record.decision))


class DemoState(StrictModel):
    profile: str
    sensors_connected: bool
    blocked_approach: Approach | None = None
    speed: int = Field(default=1, ge=1, le=MAX_SPEED)


class ExtraVehicles(StrictModel):
    approach: Approach
    count: int = Field(ge=1, le=20)


class AddedVehicles(BaseModel):
    added: int


class StreetOut(BaseModel):
    waiting: int
    passed: int
    average_wait: float
    queues: Vehicles
    departures: Vehicles  # since the start, for the moving cars on the page

    @classmethod
    def from_domain(cls, street: Street, now: float) -> "StreetOut":
        return cls(
            **vars(street.stats(now)),
            queues=Vehicles.from_domain(street.queue_lengths()),
            departures=Vehicles.from_domain(street.departures),
        )


class Comparison(BaseModel):
    fixed: Intersection
    fixed_street: StreetOut
    smart_street: StreetOut


class Health(BaseModel):
    status: Literal["ok", "degraded", "down"]
    loop_alive: bool
    sensors_healthy: bool


def _load_by_side(loads: Mapping[Movement, float]) -> dict[Approach, float]:
    return {
        approach: sum(
            load
            for movement, load in loads.items()
            if movement.approach is approach
        )
        for approach in Approach
    }


def _by_approach[T](values: Mapping[Movement, T]) -> dict[str, dict[str, T]]:
    return {
        approach.value: {
            turn.value: values[Movement(approach, turn)] for turn in Turn
        }
        for approach in Approach
    }
