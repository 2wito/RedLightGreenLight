import pytest

from traffic_controller.domains.control.fixed_cycle import (
    FixedCycleSettings,
    next_fixed_phase,
)
from traffic_controller.domains.intersection.phases import (
    PHASE_MOVEMENTS,
    Phase,
)
from traffic_controller.shared.movements import ALL_MOVEMENTS

SETTINGS = FixedCycleSettings()


def test_cycle_repeats_and_serves_every_movement():
    phase = None
    seen = []
    for _ in range(8):
        phase = next_fixed_phase(phase, SETTINGS).phase
        seen.append(phase)

    assert seen[:4] == [
        Phase.NS_THROUGH,
        Phase.NS_LEFT,
        Phase.EW_THROUGH,
        Phase.EW_LEFT,
    ]
    assert seen[4:] == seen[:4]
    served = set().union(*(PHASE_MOVEMENTS[item] for item in seen))
    assert served == set(ALL_MOVEMENTS)


@pytest.mark.parametrize(
    ("current", "expected"),
    [
        (Phase.N_ALL, Phase.EW_THROUGH),
        (Phase.S_ALL, Phase.EW_THROUGH),
        (Phase.E_ALL, Phase.NS_THROUGH),
        (Phase.W_ALL, Phase.NS_THROUGH),
    ],
)
def test_entering_from_one_side_serves_the_crossing_road(current, expected):
    assert next_fixed_phase(current, SETTINGS).phase is expected


def test_green_times_come_from_the_settings():
    settings = FixedCycleSettings(through_green_seconds=30, left_green_seconds=12)

    assert next_fixed_phase(None, settings).green_seconds == 30
    assert next_fixed_phase(Phase.NS_THROUGH, settings).green_seconds == 12


@pytest.mark.parametrize("seconds", [0, -1, float("nan")])
def test_invalid_settings_are_rejected(seconds):
    with pytest.raises(ValueError):
        FixedCycleSettings(left_green_seconds=seconds)


def test_defaults_and_short_green_times():
    assert FixedCycleSettings() == FixedCycleSettings(20, 10)
    assert FixedCycleSettings(0.5, 0.5).left_green_seconds == 0.5
