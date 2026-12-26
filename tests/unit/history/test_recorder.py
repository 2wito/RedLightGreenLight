from datetime import UTC, datetime

from traffic_controller.domains.control.models import ControlMode, Decision
from traffic_controller.domains.history.models import DecisionRecord
from traffic_controller.domains.history.recorder import DecisionRecorder
from traffic_controller.domains.intersection.phases import Phase
from traffic_controller.domains.prioritization.models import SelectionReason


def test_decision_is_saved_with_the_time_it_was_made():
    class FakeRepository:
        def __init__(self):
            self.saved = []

        def save(self, record):
            self.saved.append(record)

    repository = FakeRepository()
    moment = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    decision = Decision(
        Phase.NS_LEFT, 12, ControlMode.SMART, SelectionReason.OVERDUE
    )

    DecisionRecorder(repository, utc_now=lambda: moment).record(decision)

    assert repository.saved == [DecisionRecord(moment, decision)]
