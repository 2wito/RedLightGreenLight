from traffic_controller.domains.alerts.center import AlertCenter
from traffic_controller.domains.alerts.models import (
    Alert,
    AlertKind,
    StallSettings,
)
from traffic_controller.domains.control.models import Light
from traffic_controller.shared.movements import ALL_MOVEMENTS

LANE = ALL_MOVEMENTS[0]
GREEN = {movement: Light.GREEN for movement in ALL_MOVEMENTS}
SENSORS_LOST = AlertKind.SENSORS_LOST


def test_no_alerts_when_everything_works():
    center = AlertCenter(StallSettings())
    center.update({LANE: 0}, GREEN, outage_seconds=None, now=0)

    assert center.active == ()


def test_sensor_outage_is_an_alert_until_it_ends():
    center = AlertCenter(StallSettings())
    center.update(None, GREEN, outage_seconds=7, now=0)
    assert center.active == (Alert(SENSORS_LOST, 7),)

    center.update({LANE: 0}, GREEN, outage_seconds=None, now=1)
    assert center.active == ()


def test_stall_and_outage_can_be_active_together():
    center = AlertCenter(StallSettings())
    for now in range(130):
        center.update({LANE: 5}, GREEN, outage_seconds=None, now=now)
    center.update(None, GREEN, outage_seconds=5, now=130)

    assert center.active == (
        Alert(SENSORS_LOST, 5),
        Alert(AlertKind.TRAFFIC_STALLED, 130, LANE),
    )


def test_returning_sensors_do_not_cause_a_false_alarm():
    center = AlertCenter(StallSettings())
    for now in range(10):
        center.update({LANE: 5}, GREEN, outage_seconds=None, now=now)
    for now in range(10, 200):
        center.update(None, GREEN, outage_seconds=now - 9, now=now)
    center.update({LANE: 5}, GREEN, outage_seconds=None, now=200)

    assert center.active == ()
