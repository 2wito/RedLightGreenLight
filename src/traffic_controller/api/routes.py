"""HTTP endpoints. They only translate, all decisions are in the domains.

Endpoints that touch the controller are async, so they share one thread with
the control loop and never run in the middle of a step.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from traffic_controller.api.schemas import (
    DecisionOut,
    Emergency,
    Health,
    Lights,
    State,
    Vehicles,
)
from traffic_controller.bootstrap import System
from traffic_controller.domains.history.ports import HistoryUnavailableError
from traffic_controller.domains.sensing.models import SensorReading

router = APIRouter()


def get_system(request: Request) -> System:
    return request.app.state.system


SystemDep = Annotated[System, Depends(get_system)]


@router.post("/readings", status_code=202)
async def submit_reading(vehicles: Vehicles, system: SystemDep) -> None:
    reading = SensorReading(vehicles.to_domain(), system.clock.now())
    system.sensors.submit(reading)


@router.post("/emergencies", status_code=201)
async def report_emergency(
    emergency: Emergency, system: SystemDep, response: Response
) -> Emergency:
    """Safe to repeat: a vehicle that was already reported returns 200."""
    if not system.controller.report_emergency(emergency.to_domain()):
        response.status_code = 200
    return emergency


@router.delete("/emergencies/{vehicle_id}", status_code=204)
async def clear_emergency(vehicle_id: str, system: SystemDep) -> None:
    if not system.controller.clear_emergency(vehicle_id):
        raise HTTPException(404, "Unknown emergency vehicle")


@router.get("/state")
async def get_state(system: SystemDep) -> State:
    frame = system.signals.current
    if frame is None:
        raise HTTPException(503, "The traffic lights are not available")
    vehicles = system.loop.vehicles
    return State(
        mode=system.controller.mode,
        stage=frame.stage,
        phase=frame.phase,
        next_phase=system.controller.next_phase,
        stage_seconds=system.controller.stage_seconds(system.clock.now()),
        lights=Lights.from_domain(frame.lights),
        vehicles=None if vehicles is None else Vehicles.from_domain(vehicles),
        emergencies=[
            Emergency.from_domain(item)
            for item in system.controller.emergencies
        ],
    )


@router.get("/decisions")
def get_decisions(
    system: SystemDep, limit: Annotated[int, Query(ge=1, le=500)] = 50
) -> list[DecisionOut]:
    """Not async, so a slow disk cannot delay the control loop."""
    try:
        records = system.history.recent(limit)
    except HistoryUnavailableError as error:
        raise HTTPException(503, "History is not available") from error
    return [DecisionOut.from_domain(record) for record in records]


@router.get("/health")
async def get_health(system: SystemDep, response: Response) -> Health:
    loop_alive = system.loop.is_alive()
    sensors_healthy = system.monitor.is_healthy
    if not loop_alive:
        response.status_code = 503
        status = "down"
    else:
        status = "ok" if sensors_healthy else "degraded"
    return Health(
        status=status, loop_alive=loop_alive, sensors_healthy=sensors_healthy
    )
