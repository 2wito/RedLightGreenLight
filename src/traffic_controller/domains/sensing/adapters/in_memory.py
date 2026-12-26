"""Holds the latest reading sent by the API or the simulation."""

from traffic_controller.domains.sensing.models import SensorReading


class InMemorySensors:
    def __init__(self) -> None:
        self._latest: SensorReading | None = None

    def submit(self, reading: SensorReading) -> None:
        self._latest = reading

    def latest(self) -> SensorReading | None:
        return self._latest
