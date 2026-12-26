import pytest

from traffic_controller.domains.prioritization.models import (
    MovementDemand,
    PrioritySettings,
)


@pytest.mark.parametrize(
    ("vehicles", "waiting"),
    [(-1, 0), (0, -1), (1, float("nan")), (1, float("inf"))],
)
def test_impossible_demand_is_rejected(vehicles, waiting):
    with pytest.raises(ValueError):
        MovementDemand(vehicles, waiting)


@pytest.mark.parametrize(
    "overrides",
    [
        {"wait_scale_seconds": 0},
        {"max_wait_seconds": 0},
        {"startup_seconds": -1},
        {"seconds_per_vehicle": 0},
        {"min_green_seconds": 0},
        {"min_green_seconds": 50, "max_green_seconds": 45},
        {"max_green_seconds": float("nan")},
    ],
)
def test_invalid_settings_are_rejected(overrides):
    with pytest.raises(ValueError):
        PrioritySettings(**overrides)


def test_settings_at_their_limits_are_accepted():
    PrioritySettings(startup_seconds=0)
    PrioritySettings(seconds_per_vehicle=0.5)
    PrioritySettings(min_green_seconds=20, max_green_seconds=20)
