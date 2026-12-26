import pytest

from traffic_controller.domains.control.models import SignalTimings, Stage
from traffic_controller.domains.control.signal_machine import SignalMachine
from traffic_controller.domains.intersection.phases import Phase

# Defaults: green at least 7s, yellow 3s, all-red 2s.


def machine_in_green(phase=Phase.NS_THROUGH, seconds=10) -> SignalMachine:
    """Green starts at t=2."""
    machine = SignalMachine(SignalTimings(), now=0)
    machine.change_to(phase, seconds, now=0)
    machine.tick(2)
    return machine


def test_starts_all_red_and_waits_for_a_phase():
    machine = SignalMachine(SignalTimings(), now=0)
    machine.tick(100)

    assert machine.stage is Stage.ALL_RED
    assert machine.phase is None
    assert machine.needs_phase


def test_first_green_waits_for_the_all_red_time():
    machine = SignalMachine(SignalTimings(), now=0)
    machine.change_to(Phase.NS_THROUGH, 10, now=0)

    machine.tick(1.9)
    assert machine.stage is Stage.ALL_RED

    machine.tick(2)
    assert (machine.stage, machine.phase) == (Stage.GREEN, Phase.NS_THROUGH)


def test_change_goes_through_yellow_and_all_red():
    machine = machine_in_green()
    machine.change_to(Phase.EW_THROUGH, 10, now=12)
    seen = []
    for now in (12, 14.9, 15, 16.9, 17):
        machine.tick(now)
        seen.append((machine.stage, machine.phase))

    assert seen == [
        (Stage.YELLOW, Phase.NS_THROUGH),
        (Stage.YELLOW, Phase.NS_THROUGH),
        (Stage.ALL_RED, None),
        (Stage.ALL_RED, None),
        (Stage.GREEN, Phase.EW_THROUGH),
    ]


def test_late_tick_never_skips_a_stage():
    machine = machine_in_green()
    machine.change_to(Phase.EW_THROUGH, 10, now=12)

    machine.tick(500)
    assert machine.stage is Stage.ALL_RED
    machine.tick(501)
    assert machine.stage is Stage.ALL_RED
    machine.tick(502)
    assert machine.stage is Stage.GREEN


def test_green_is_finished_after_the_planned_time():
    machine = machine_in_green(seconds=10)

    assert not machine.is_green_finished(11.9)
    assert machine.is_green_finished(12)


def test_planned_green_is_never_below_the_minimum():
    machine = machine_in_green(seconds=1)

    assert not machine.is_green_finished(8.9)
    assert machine.is_green_finished(9)


def test_leaving_green_before_the_minimum_is_rejected():
    machine = machine_in_green()

    with pytest.raises(ValueError):
        machine.change_to(Phase.EW_THROUGH, 10, now=8.9)
    assert machine.stage is Stage.GREEN


def test_changing_to_the_phase_that_is_already_green_is_rejected():
    machine = machine_in_green()

    with pytest.raises(ValueError):
        machine.change_to(Phase.NS_THROUGH, 10, now=12)


def test_next_phase_can_be_replaced_during_the_change():
    machine = machine_in_green()
    machine.change_to(Phase.EW_THROUGH, 10, now=12)
    machine.change_to(Phase.W_ALL, 10, now=13)

    machine.tick(14.9)
    assert machine.stage is Stage.YELLOW  # the clearance time did not restart
    machine.tick(15)
    machine.tick(17)
    assert machine.phase is Phase.W_ALL


def test_force_all_red_drops_the_plan():
    machine = machine_in_green()
    machine.force_all_red(5)

    assert machine.stage is Stage.ALL_RED
    assert machine.needs_phase


@pytest.mark.parametrize(
    "overrides",
    [
        {"yellow_seconds": 0},
        {"all_red_seconds": 0},
        {"min_green_seconds": -1},
        {"yellow_seconds": float("nan")},
    ],
)
def test_unsafe_timings_are_rejected(overrides):
    with pytest.raises(ValueError):
        SignalTimings(**overrides)
