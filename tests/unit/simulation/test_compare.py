from traffic_controller.domains.control.models import ControlMode
from traffic_controller.shared.movements import ALL_MOVEMENTS
from traffic_controller.simulation.compare import (
    PROFILES,
    simulate,
    summarize,
)


def test_summary_of_waits():
    result = summarize([0, 10, 20, 90], still_waiting=1)

    assert result.vehicles == 4
    assert result.average_wait == 30
    assert result.longest_wait == 90
    assert result.still_waiting == 1


def test_no_traffic_gives_an_empty_result():
    result = summarize([], still_waiting=0)

    assert (result.vehicles, result.average_wait, result.longest_wait) == (
        0,
        0,
        0,
    )


def test_both_modes_face_exactly_the_same_vehicles():
    flows = PROFILES["balanced"]

    smart = simulate(flows, ControlMode.SMART, seconds=600, seed=3)
    fixed = simulate(flows, ControlMode.FIXED, seconds=600, seed=3)

    assert smart.vehicles == fixed.vehicles > 0
    assert smart != fixed


def test_every_profile_covers_all_movements():
    for flows in PROFILES.values():
        assert set(flows) == set(ALL_MOVEMENTS)
