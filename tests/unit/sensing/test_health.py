from traffic_controller.domains.sensing.adapters.in_memory import (
    InMemorySensors,
)
from traffic_controller.domains.sensing.health import SensorMonitor
from traffic_controller.domains.sensing.models import (
    SensorReading,
    SensorSettings,
)
from traffic_controller.shared.movements import ALL_MOVEMENTS

# Defaults: 5s timeout, 3 good readings to recover.


class Bench:
    def __init__(self):
        self.sensors = InMemorySensors()
        self.monitor = SensorMonitor(self.sensors, SensorSettings())

    def send(self, now, count=1, received_at=None):
        vehicles = {movement: count for movement in ALL_MOVEMENTS}
        at = now if received_at is None else received_at
        self.sensors.submit(SensorReading(vehicles, at))
        return self.monitor.read(now)

    def recover(self):
        """Healthy from t=2."""
        for now in range(3):
            result = self.send(now)
        return result


def test_no_data_before_the_first_reading():
    assert Bench().monitor.read(0) is None


def test_data_is_trusted_after_three_good_readings():
    bench = Bench()

    assert bench.send(0) is None
    assert bench.send(1) is None
    assert set(bench.send(2).values()) == {1}


def test_the_same_reading_is_counted_once():
    bench = Bench()
    bench.send(0)

    assert [bench.monitor.read(now) for now in (1, 2, 3)] == [None] * 3


def test_short_gap_uses_the_last_good_reading():
    bench = Bench()
    bench.recover()

    assert set(bench.monitor.read(6.9).values()) == {1}


def test_silence_reaches_the_timeout():
    bench = Bench()
    bench.recover()

    assert bench.monitor.read(7) is None


def test_bad_readings_are_ignored_and_then_time_out():
    bench = Bench()
    bench.recover()

    assert set(bench.send(3, count=-1).values()) == {1}
    assert bench.send(7, count=-1) is None


def test_recovery_needs_consecutive_good_readings():
    bench = Bench()
    bench.recover()
    bench.monitor.read(50)

    results = [
        bench.send(51),
        bench.send(52),
        bench.send(53, count=-1),
        bench.send(54),
        bench.send(55),
        bench.send(56),
    ]

    assert results[:5] == [None] * 5
    assert results[5] is not None


def test_readings_spread_too_far_apart_do_not_recover():
    bench = Bench()

    for now in range(0, 60, 6):
        assert bench.send(now) is None
        assert bench.monitor.read(now + 5) is None


def test_old_and_future_readings_are_not_trusted():
    bench = Bench()

    for now in range(100, 110):
        assert bench.send(now, received_at=now - 50) is None
    for now in range(110, 120):
        assert bench.send(now, received_at=now + 50) is None


def test_source_failure_is_treated_as_silence():
    class BrokenSensors:
        def latest(self):
            raise ConnectionError("sensor offline")

    monitor = SensorMonitor(BrokenSensors(), SensorSettings())

    assert monitor.read(0) is None
    assert monitor.read(10) is None


def test_outage_is_measured_from_the_last_good_reading():
    bench = Bench()
    bench.recover()
    assert bench.monitor.outage_seconds(2) is None

    bench.monitor.read(6.9)
    assert bench.monitor.outage_seconds(6.9) is None
    bench.monitor.read(10)
    assert bench.monitor.outage_seconds(10) == 8


def test_outage_ends_only_after_recovery():
    bench = Bench()
    bench.recover()
    bench.monitor.read(50)
    bench.send(51)
    bench.send(52)
    assert bench.monitor.outage_seconds(52) == 50

    bench.send(53)
    assert bench.monitor.outage_seconds(53) is None


def test_sensors_that_never_connect_are_an_outage_after_the_timeout():
    bench = Bench()
    bench.monitor.read(100)
    assert bench.monitor.outage_seconds(104.9) is None

    bench.monitor.read(105)
    assert bench.monitor.outage_seconds(105) == 5
