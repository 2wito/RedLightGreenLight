from traffic_controller.domains.control.adapters.in_memory_signals import (
    InMemorySignals,
)
from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.emergency import EmergencyRequest
from traffic_controller.domains.control.models import (
    ControlMode,
    Decision,
    Light,
    Stage,
)
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.phases import (
    PHASE_MOVEMENTS,
    Phase,
)
from traffic_controller.domains.intersection.safety_guard import (
    SafetyGuard,
    SafetyVerdict,
)
from traffic_controller.domains.prioritization.models import SelectionReason
from traffic_controller.shared.movements import (
    ALL_MOVEMENTS,
    Approach,
    Movement,
    Turn,
)

NORTH_THROUGH = Movement(Approach.NORTH, Turn.THROUGH)
SOUTH_THROUGH = Movement(Approach.SOUTH, Turn.THROUGH)
EAST_THROUGH = Movement(Approach.EAST, Turn.THROUGH)
WEST_THROUGH = Movement(Approach.WEST, Turn.THROUGH)
NS_QUEUE = {NORTH_THROUGH: 4, SOUTH_THROUGH: 4}  # planned green: 10s
EW_QUEUE = {EAST_THROUGH: 4, WEST_THROUGH: 4}


class RejectingGuard(SafetyGuard):
    def check(self, active):
        active = tuple(active)
        if not active:
            return SafetyVerdict(frozenset())
        return SafetyVerdict(frozenset(), ((active[0], active[-1]),))


class RecordingListener:
    def __init__(self):
        self.decisions = []

    def record(self, decision):
        self.decisions.append(decision)


def make_controller(guard=None, listener=None):
    signals = InMemorySignals()
    controller = TrafficController(
        signals=signals,
        guard=guard or SafetyGuard(),
        settings=ControlSettings(),
        now=-3,  # the 5s startup clearance ends at t=2
        listener=listener,
    )
    return controller, signals


def run(controller, vehicles, start, end):
    """Tick once a second and return the last frame."""
    for now in range(start, end + 1):
        frame = controller.tick(vehicles, now)
    return frame


def test_opens_the_busiest_phase_after_all_red():
    controller, signals = make_controller()

    assert run(controller, NS_QUEUE, 0, 1).stage is Stage.ALL_RED
    frame = run(controller, NS_QUEUE, 2, 2)

    assert frame.phase is Phase.NS_THROUGH
    for movement in ALL_MOVEMENTS:
        is_open = movement in PHASE_MOVEMENTS[Phase.NS_THROUGH]
        assert frame.lights[movement] is (Light.GREEN if is_open else Light.RED)
    assert signals.current == frame


def test_planned_green_is_kept_when_demand_changes():
    controller, _ = make_controller()
    run(controller, NS_QUEUE, 0, 2)

    assert run(controller, EW_QUEUE, 3, 11).stage is Stage.GREEN
    assert run(controller, EW_QUEUE, 12, 12).stage is Stage.YELLOW
    assert run(controller, EW_QUEUE, 13, 17).phase is Phase.EW_THROUGH


def test_yellow_is_shown_only_to_the_closing_phase():
    controller, _ = make_controller()
    run(controller, NS_QUEUE, 0, 2)
    frame = run(controller, EW_QUEUE, 3, 12)

    assert frame.lights[NORTH_THROUGH] is Light.YELLOW
    assert frame.lights[EAST_THROUGH] is Light.RED


def test_green_rests_when_nobody_else_waits():
    controller, _ = make_controller()

    assert run(controller, NS_QUEUE, 0, 300).phase is Phase.NS_THROUGH
    assert run(controller, {}, 301, 400).phase is Phase.NS_THROUGH


def test_resting_green_responds_at_once_to_a_new_vehicle():
    controller, _ = make_controller()
    run(controller, {}, 0, 100)

    assert run(controller, {EAST_THROUGH: 1}, 101, 101).stage is Stage.YELLOW


def test_busy_phase_gives_way_at_the_maximum_green():
    controller, _ = make_controller()
    vehicles = {NORTH_THROUGH: 50, SOUTH_THROUGH: 50, EAST_THROUGH: 1}

    # Green starts at t=2, and the maximum is 90s.
    assert run(controller, vehicles, 0, 91).stage is Stage.GREEN
    assert run(controller, vehicles, 92, 92).stage is Stage.YELLOW
    frame = run(controller, vehicles, 93, 97)
    assert frame.lights[EAST_THROUGH] is Light.GREEN


def test_rejected_output_stays_all_red():
    controller, signals = make_controller(guard=RejectingGuard())

    for now in range(60):
        frame = controller.tick(NS_QUEUE, now)
        assert set(frame.lights.values()) == {Light.RED}
        assert frame.stage is Stage.ALL_RED
        assert signals.current == frame


def test_without_sensor_data_runs_the_fixed_cycle():
    controller, _ = make_controller()
    opened = []
    for now in range(100):
        frame = controller.tick(None, now)
        if frame.stage is Stage.GREEN and frame.phase not in opened:
            opened.append(frame.phase)

    assert controller.mode is ControlMode.FIXED
    assert opened == [
        Phase.NS_THROUGH,
        Phase.NS_LEFT,
        Phase.EW_THROUGH,
        Phase.EW_LEFT,
    ]


def test_losing_sensors_reports_fixed_mode_but_keeps_the_planned_green():
    controller, _ = make_controller()
    run(controller, NS_QUEUE, 0, 5)
    assert controller.mode is ControlMode.SMART

    assert run(controller, None, 6, 11).phase is Phase.NS_THROUGH
    assert controller.mode is ControlMode.FIXED
    assert run(controller, None, 12, 12).stage is Stage.YELLOW
    assert run(controller, None, 13, 17).phase is Phase.NS_LEFT


def test_returns_to_smart_mode_at_the_next_decision():
    controller, _ = make_controller()
    run(controller, None, 0, 10)

    run(controller, EW_QUEUE, 11, 21)
    assert controller.mode is ControlMode.FIXED
    run(controller, EW_QUEUE, 22, 27)
    assert controller.mode is ControlMode.SMART


def test_algorithm_failure_falls_back_to_the_fixed_cycle(monkeypatch):
    def broken(*args):
        raise RuntimeError("bug in the algorithm")

    controller, _ = make_controller()
    monkeypatch.setattr(
        "traffic_controller.domains.control.controller.select_phase", broken
    )

    assert run(controller, EW_QUEUE, 0, 2).phase is Phase.NS_THROUGH
    assert controller.mode is ControlMode.FIXED

    monkeypatch.undo()
    run(controller, EW_QUEUE, 3, 27)
    assert controller.mode is ControlMode.SMART


def test_emergency_waits_for_minimum_green_then_opens_its_approach():
    controller, _ = make_controller()
    run(controller, NS_QUEUE, 0, 3)
    controller.report_emergency(EmergencyRequest("a", EAST_THROUGH))

    assert run(controller, NS_QUEUE, 4, 8).stage is Stage.GREEN
    assert controller.mode is ControlMode.EMERGENCY
    assert run(controller, NS_QUEUE, 9, 9).stage is Stage.YELLOW
    assert run(controller, NS_QUEUE, 10, 13).stage is Stage.ALL_RED
    assert run(controller, NS_QUEUE, 14, 14).phase is Phase.E_ALL


def test_emergency_keeps_a_green_that_already_serves_it():
    controller, _ = make_controller()
    run(controller, NS_QUEUE, 0, 3)
    controller.report_emergency(EmergencyRequest("a", NORTH_THROUGH))

    for now in range(4, 60):
        assert controller.tick(EW_QUEUE, now).phase is Phase.NS_THROUGH


def test_emergency_during_a_change_replaces_the_next_phase():
    controller, _ = make_controller()
    run(controller, NS_QUEUE, 0, 2)
    assert run(controller, EW_QUEUE, 3, 13).stage is Stage.YELLOW
    controller.report_emergency(EmergencyRequest("a", NORTH_THROUGH))

    assert run(controller, EW_QUEUE, 14, 17).phase is Phase.N_ALL


def test_emergency_during_a_change_keeps_a_next_phase_that_serves_it():
    controller, _ = make_controller()
    run(controller, NS_QUEUE, 0, 2)
    run(controller, EW_QUEUE, 3, 13)
    controller.report_emergency(EmergencyRequest("a", EAST_THROUGH))

    assert run(controller, EW_QUEUE, 14, 17).phase is Phase.EW_THROUGH


def test_normal_control_resumes_after_the_vehicle_passes():
    controller, _ = make_controller()
    controller.report_emergency(EmergencyRequest("a", EAST_THROUGH))
    assert run(controller, NS_QUEUE, 0, 20).phase is Phase.E_ALL

    assert controller.clear_emergency("a")
    assert run(controller, NS_QUEUE, 21, 21).stage is Stage.YELLOW
    assert controller.mode is ControlMode.SMART
    assert run(controller, NS_QUEUE, 22, 26).phase is Phase.NS_THROUGH


def test_forgotten_emergency_ends_by_itself():
    controller, _ = make_controller()
    controller.report_emergency(EmergencyRequest("a", EAST_THROUGH))

    assert run(controller, None, 0, 59).phase is Phase.E_ALL
    assert run(controller, None, 60, 60).stage is Stage.YELLOW
    assert controller.mode is ControlMode.FIXED


def test_two_emergencies_are_served_in_order():
    controller, _ = make_controller()
    controller.report_emergency(EmergencyRequest("a", EAST_THROUGH))
    controller.report_emergency(EmergencyRequest("b", NORTH_THROUGH))

    assert run(controller, {}, 0, 20).phase is Phase.E_ALL
    controller.clear_emergency("a")
    assert run(controller, {}, 21, 26).phase is Phase.N_ALL


def test_every_phase_change_is_reported_once():
    listener = RecordingListener()
    controller, _ = make_controller(listener=listener)

    run(controller, NS_QUEUE, 0, 11)
    run(controller, EW_QUEUE, 12, 20)
    controller.report_emergency(EmergencyRequest("a", NORTH_THROUGH))
    run(controller, EW_QUEUE, 21, 40)
    controller.clear_emergency("a")
    run(controller, None, 41, 50)

    smart, fixed, emergency = (
        ControlMode.SMART,
        ControlMode.FIXED,
        ControlMode.EMERGENCY,
    )
    assert listener.decisions == [
        Decision(Phase.NS_THROUGH, 10, smart, SelectionReason.HIGHEST_SCORE),
        Decision(Phase.EW_THROUGH, 10, smart, SelectionReason.HIGHEST_SCORE),
        Decision(Phase.N_ALL, 7, emergency, SelectionReason.EMERGENCY),
        Decision(Phase.EW_THROUGH, 20, fixed, SelectionReason.FIXED_CYCLE),
    ]


def test_green_continues_after_the_plan_while_its_phase_still_wins():
    controller, _ = make_controller()
    vehicles = {NORTH_THROUGH: 9, SOUTH_THROUGH: 9, EAST_THROUGH: 1}

    # Planned until t=22, and the maximum is only at t=92.
    run(controller, vehicles, 0, 2)
    for now in range(3, 61):
        assert controller.tick(vehicles, now).stage is Stage.GREEN


def test_algorithm_failure_in_smart_mode_is_reported_as_fixed(monkeypatch):
    def broken(*args):
        raise RuntimeError("bug in the algorithm")

    controller, _ = make_controller()
    run(controller, NS_QUEUE, 0, 11)
    assert controller.mode is ControlMode.SMART
    monkeypatch.setattr(
        "traffic_controller.domains.control.controller.select_phase", broken
    )

    assert run(controller, NS_QUEUE, 12, 12).stage is Stage.YELLOW
    assert controller.mode is ControlMode.FIXED


def test_load_grows_with_vehicles_and_waiting_time():
    controller, _ = make_controller()  # created at t=-3
    run(controller, NS_QUEUE, 0, 10)
    load = controller.load({NORTH_THROUGH: 5, EAST_THROUGH: 5}, now=57)

    assert load[EAST_THROUGH] == 5 * (1 + 60 / 60)
    assert 5 < load[NORTH_THROUGH] < load[EAST_THROUGH]
