"""The JSON format of the API, and its translation to domain objects."""

from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from traffic_controller.domains.control.emergency import EmergencyRequest
from traffic_controller.domains.control.models import (
    ControlMode,
    Light,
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
    vehicle_id: str = Field(min_length=1, max_length=64)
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


class State(BaseModel):
    mode: ControlMode
    stage: Stage
    phase: Phase | None
    next_phase: Phase | None
    stage_seconds: float
    lights: Lights
    vehicles: Vehicles | None = Field(
        description="Null when there is no trusted sensor data"
    )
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


class Health(BaseModel):
    status: Literal["ok", "degraded", "down"]
    loop_alive: bool
    sensors_healthy: bool


def _by_approach[T](values: Mapping[Movement, T]) -> dict[str, dict[str, T]]:
    return {
        approach.value: {
            turn.value: values[Movement(approach, turn)] for turn in Turn
        }
        for approach in Approach
    }
