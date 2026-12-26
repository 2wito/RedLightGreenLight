import pytest

from traffic_controller.domains.alerts.models import StallSettings
from traffic_controller.domains.alerts.stall_detector import StallDetector
from traffic_controller.domains.control.models import Light
from traffic_controller.shared.movements import ALL_MOVEMENTS

LANE, OTHER = ALL_MOVEMENTS[:2]

# Defaults: 120s without movement, at least 20s of them on green.


def watch(detector, count, light, start, end):
    """One update a second. `count` may be a function of the time."""
    for now in range(start, end + 1):
        vehicles = count(now) if callable(count) else count
        detector.update({LANE: vehicles}, {LANE: light}, now)


@pytest.fixture
def detector():
    return StallDetector(StallSettings())


def test_queue_that_never_moves_on_green_is_stalled(detector):
    watch(detector, 5, Light.GREEN, 0, 119)
    assert detector.stalled(119) == {}

    watch(detector, 5, Light.GREEN, 120, 120)
    assert detector.stalled(120) == {LANE: 120}


def test_growing_queue_that_never_moves_is_stalled(detector):
    watch(detector, lambda now: 1 + now // 10, Light.GREEN, 0, 130)

    assert LANE in detector.stalled(130)


@pytest.mark.parametrize("light", [Light.RED, Light.YELLOW])
def test_waiting_without_green_is_normal(detector, light):
    watch(detector, 5, light, 0, 1000)

    assert detector.stalled(1000) == {}


def test_enough_green_is_needed_before_the_alert(detector):
    watch(detector, 5, Light.RED, 0, 199)
    watch(detector, 5, Light.GREEN, 200, 219)
    assert detector.stalled(219) == {}

    watch(detector, 5, Light.GREEN, 220, 220)
    assert detector.stalled(220) == {LANE: 220}


def test_moving_queue_is_not_stalled(detector):
    watch(detector, lambda now: 5 + now % 30, Light.GREEN, 0, 1000)

    assert detector.stalled(1000) == {}


def test_empty_lane_is_not_stalled(detector):
    watch(detector, 0, Light.GREEN, 0, 1000)

    assert detector.stalled(1000) == {}


def test_alert_ends_when_a_vehicle_leaves(detector):
    watch(detector, 5, Light.GREEN, 0, 200)
    watch(detector, 4, Light.GREEN, 201, 201)

    assert detector.stalled(201) == {}


def test_time_without_data_does_not_count_as_green(detector):
    watch(detector, 5, Light.GREEN, 0, 10)
    detector.pause()
    watch(detector, 5, Light.RED, 500, 501)

    assert detector.stalled(501) == {}


def test_known_stall_is_remembered_while_data_is_missing(detector):
    watch(detector, 5, Light.GREEN, 0, 150)
    detector.pause()

    assert detector.stalled(160) == {LANE: 160}


def test_lanes_are_independent(detector):
    for now in range(200):
        detector.update(
            {LANE: 5, OTHER: 5 + now % 7},
            {LANE: Light.GREEN, OTHER: Light.GREEN},
            now,
        )

    assert set(detector.stalled(199)) == {LANE}


@pytest.mark.parametrize("seconds", [0, -1, float("nan")])
def test_invalid_settings_are_rejected(seconds):
    with pytest.raises(ValueError):
        StallSettings(stalled_seconds=seconds)
    with pytest.raises(ValueError):
        StallSettings(min_green_seconds=seconds)
