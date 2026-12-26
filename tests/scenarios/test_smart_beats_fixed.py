"""The reason this project exists: less waiting than a fixed cycle."""

import pytest

from traffic_controller.domains.control.models import ControlMode
from traffic_controller.simulation.compare import PROFILES, average_over_seeds


@pytest.mark.parametrize("profile", PROFILES)
def test_smart_control_shortens_the_average_wait(profile):
    smart, fixed = (
        average_over_seeds(PROFILES[profile], mode, seconds=1800, seeds=[1, 2])
        for mode in (ControlMode.SMART, ControlMode.FIXED)
    )

    assert smart.average_wait < fixed.average_wait
    assert smart.still_waiting <= fixed.still_waiting
