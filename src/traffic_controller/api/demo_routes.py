"""Controls for the demo traffic. Added only when the demo is on."""

from fastapi import APIRouter, HTTPException

from traffic_controller.api.routes import SystemDep
from traffic_controller.api.schemas import (
    AddedVehicles,
    Comparison,
    DemoState,
    ExtraVehicles,
    Intersection,
    StreetOut,
)

demo_router = APIRouter()


@demo_router.get("/demo")
async def get_demo(system: SystemDep) -> DemoState:
    return DemoState(
        profile=system.demo.profile,
        sensors_connected=system.demo.sensors_connected,
        blocked_approach=system.demo.blocked_approach,
        speed=system.demo.clock.speed,
    )


@demo_router.put("/demo")
async def change_demo(change: DemoState, system: SystemDep) -> DemoState:
    try:
        system.demo.select_profile(change.profile)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    system.demo.sensors_connected = change.sensors_connected
    system.demo.blocked_approach = change.blocked_approach
    system.demo.clock.speed = change.speed
    return change


@demo_router.post("/demo/vehicles")
async def add_vehicles(
    extra: ExtraVehicles, system: SystemDep
) -> AddedVehicles:
    """The same vehicles join both intersections, while there is room."""
    added = system.demo.add_vehicles(extra.approach, extra.count)
    return AddedVehicles(added=added)


@demo_router.get("/demo/comparison")
async def compare_intersections(system: SystemDep) -> Comparison:
    """The fixed-cycle intersection, and the waits in both of them."""
    demo, now = system.demo, system.clock.now()
    return Comparison(
        fixed=Intersection.from_domain(
            demo.fixed_controller,
            demo.fixed_frame,
            demo.fixed.queue_lengths(),
            now,
        ),
        fixed_street=StreetOut.from_domain(demo.fixed, now),
        smart_street=StreetOut.from_domain(demo.smart, now),
    )
