"""Controls for the demo traffic. Added only when the demo is on."""

from fastapi import APIRouter, HTTPException

from traffic_controller.api.routes import SystemDep
from traffic_controller.api.schemas import DemoState

demo_router = APIRouter()


@demo_router.get("/demo")
async def get_demo(system: SystemDep) -> DemoState:
    return DemoState(
        profile=system.demo.profile,
        sensors_connected=system.demo.sensors_connected,
    )


@demo_router.put("/demo")
async def change_demo(change: DemoState, system: SystemDep) -> DemoState:
    try:
        system.demo.select_profile(change.profile)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    system.demo.sensors_connected = change.sensors_connected
    return change
