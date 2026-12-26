"""What the controller needs from the outside world."""

from typing import Protocol

from traffic_controller.domains.control.models import Decision, SignalFrame


class SignalOutput(Protocol):
    def apply(self, frame: SignalFrame) -> None:
        """Show the frame on the traffic lights."""


class DecisionListener(Protocol):
    def record(self, decision: Decision) -> None:
        """Called each time the controller chooses the next phase."""
