"""A decision together with the time it was made."""

from dataclasses import dataclass
from datetime import datetime

from traffic_controller.domains.control.models import Decision


@dataclass(frozen=True)
class DecisionRecord:
    decided_at: datetime
    decision: Decision
