"""Controls for the demo traffic. Added only when the demo is on."""

from fastapi import APIRouter, HTTPException

from traffic_controller.api.routes import SystemDep
from traffic_controller.api.schemas import (
    Comparison,
    DemoState,
    Intersection,
    Stats,
)

demo_router = APIRouter()


@demo_router.get("/demo")
async def get_demo(system: SystemDep) -> DemoState:
    return DemoState(
        profile=system.demo.profile,
        sensors_connected=system.demo.sensors_connected,
        blocked_approach=system.demo.blocked_approach,
    )


@demo_router.put("/demo")
async def change_demo(change: DemoState, system: SystemDep) -> DemoState:
    try:
        system.demo.select_profile(change.profile)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    system.demo.sensors_connected = change.sensors_connected
    system.demo.blocked_approach = change.blocked_approach
    return change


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
        fixed_stats=Stats(**vars(demo.fixed.stats(now))),
        smart_stats=Stats(**vars(demo.smart.stats(now))),
    )
