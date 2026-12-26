"""Keeps the latest lights in memory, in place of real hardware."""

from traffic_controller.domains.control.models import SignalFrame


class InMemorySignals:
    def __init__(self) -> None:
        self.current: SignalFrame | None = None

    def apply(self, frame: SignalFrame) -> None:
        self.current = frame
