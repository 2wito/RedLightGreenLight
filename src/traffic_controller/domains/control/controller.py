"""Connects the algorithm, the signal machine and the safety guard."""

import logging
from collections.abc import Mapping
from types import MappingProxyType

from traffic_controller.domains.control.emergency import (
    EmergencyQueue,
    EmergencyRequest,
    clearing_phase,
)
from traffic_controller.domains.control.fixed_cycle import next_fixed_phase
from traffic_controller.domains.control.models import (
    ControlMode,
    Decision,
    Light,
    SignalFrame,
    Stage,
)
from traffic_controller.domains.control.ports import (
    DecisionListener,
    SignalOutput,
)
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.control.signal_machine import SignalMachine
from traffic_controller.domains.control.wait_tracker import WaitTracker
from traffic_controller.domains.intersection.phases import (
    PHASE_MOVEMENTS,
    Phase,
)
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.domains.prioritization.models import (
    MovementDemand,
    PhaseSelection,
    SelectionReason,
)
from traffic_controller.domains.prioritization.scoring import score_movement
from traffic_controller.domains.prioritization.selector import select_phase
from traffic_controller.shared.movements import ALL_MOVEMENTS, Movement

logger = logging.getLogger(__name__)

_ACTIVE_LIGHT = {Stage.GREEN: Light.GREEN, Stage.YELLOW: Light.YELLOW}


class TrafficController:
    def __init__(
        self,
        signals: SignalOutput,
        guard: SafetyGuard,
        settings: ControlSettings,
        now: float,
        listener: DecisionListener | None = None,
    ) -> None:
        self._signals = signals
        self._listener = listener
        self._guard = guard
        self._timings = settings.timings
        self._priority = settings.priority
        self._fixed = settings.fixed
        self._emergencies = EmergencyQueue(settings.emergency)
        self._mode = ControlMode.FIXED
        self._machine = SignalMachine(settings.timings, now)
        self._waits = WaitTracker(now)
        self._shown_green: frozenset[Movement] = frozenset()
        self._is_display_known = True

    @property
    def mode(self) -> ControlMode:
        """Fixed as soon as data is lost, smart again at the next decision."""
        return self._mode

    @property
    def next_phase(self) -> Phase | None:
        """The phase that opens after the current yellow or all-red."""
        return self._machine.next_phase

    def stage_seconds(self, now: float) -> float:
        """How long the current light has been showing."""
        return self._machine.stage_elapsed(now)

    def load(
        self, vehicles: Mapping[Movement, int], now: float
    ) -> dict[Movement, float]:
        """How urgently each movement needs green, as the algorithm sees it."""
        demand = self._waits.build_demand(vehicles, now)
        return {
            movement: score_movement(item, self._priority)
            for movement, item in demand.items()
        }

    @property
    def emergencies(self) -> tuple[EmergencyRequest, ...]:
        """Vehicles that were reported and have not passed yet."""
        return self._emergencies.requests

    def report_emergency(self, request: EmergencyRequest) -> bool:
        """False if this vehicle was already reported.

        Raises EmergencyQueueFullError when too many vehicles are waiting.
        """
        return self._emergencies.add(request)

    def clear_emergency(self, vehicle_id: str) -> bool:
        """The vehicle has passed. False if it is unknown."""
        return self._emergencies.clear(vehicle_id)

    def tick(
        self, vehicles: Mapping[Movement, int] | None, now: float
    ) -> SignalFrame:
        """Run one control step. `vehicles` is None without trusted data."""
        if not self._is_display_known:
            # A command was lost, so the clearance starts from this moment.
            return self.force_all_red(now)
        self._waits.mark_green(self._shown_green, now)
        self._machine.tick(now)
        emergency = self._emergencies.active(now)
        if emergency is not None:
            self._serve_emergency(emergency.movement, now)
        else:
            self._run_normal_control(vehicles, now)
        return self._show_lights(now)

    def force_all_red(self, now: float) -> SignalFrame:
        """Stop all traffic at once. The next tick starts control again."""
        self._machine.force_all_red(now)
        return self._show_lights(now)

    def _show_lights(self, now: float) -> SignalFrame:
        frame = self._build_safe_frame(now)
        self._is_display_known = False
        self._signals.apply(frame)
        self._is_display_known = True
        self._shown_green = _green_movements(frame)
        return frame

    def _serve_emergency(self, movement: Movement, now: float) -> None:
        """Faster than usual, but never skips minimum green or clearance."""
        self._mode = ControlMode.EMERGENCY
        is_green = self._machine.stage is Stage.GREEN
        phase = self._machine.phase if is_green else self._machine.next_phase
        if phase is not None and movement in PHASE_MOVEMENTS[phase]:
            return
        if not is_green or self._machine.can_close(now):
            # The minimum is enough: green is held until the vehicle passes.
            selection = PhaseSelection(
                clearing_phase(movement),
                self._timings.min_green_seconds,
                SelectionReason.EMERGENCY,
            )
            self._change_phase(selection, now)

    def _run_normal_control(
        self, vehicles: Mapping[Movement, int] | None, now: float
    ) -> None:
        if vehicles is None or self._mode is ControlMode.EMERGENCY:
            self._mode = ControlMode.FIXED
        if self._machine.needs_phase or self._machine.is_green_finished(now):
            self._choose_phase(vehicles, now)

    def _choose_phase(
        self, vehicles: Mapping[Movement, int] | None, now: float
    ) -> None:
        """In smart mode, a finished green stays while its phase still wins."""
        selection = self._select_smart(vehicles, now)
        if selection is None:
            self._mode = ControlMode.FIXED
            selection = next_fixed_phase(self._machine.phase, self._fixed)
        else:
            self._mode = ControlMode.SMART
        if selection.phase is not self._machine.phase:
            self._change_phase(selection, now)

    def _change_phase(self, selection: PhaseSelection, now: float) -> None:
        self._machine.change_to(selection.phase, selection.green_seconds, now)
        decision = Decision(
            selection.phase,
            selection.green_seconds,
            self._mode,
            selection.reason,
        )
        self._report(decision)

    def _report(self, decision: Decision) -> None:
        """A failing listener must never stop the traffic lights."""
        if self._listener is None:
            return
        try:
            self._listener.record(decision)
        except Exception:
            logger.exception("Could not record a decision")

    def _select_smart(
        self, vehicles: Mapping[Movement, int] | None, now: float
    ) -> PhaseSelection | None:
        """None means that smart control is not possible right now."""
        if vehicles is None:
            return None
        try:
            demand = self._waits.build_demand(vehicles, now)
            if self._is_at_max_green(now):
                demand = self._demand_outside_phase(demand)
            return select_phase(demand, self._machine.phase, self._priority)
        except Exception:
            logger.exception("Prioritization failed, using the fixed cycle")
            return None

    def _is_at_max_green(self, now: float) -> bool:
        return (
            self._machine.stage is Stage.GREEN
            and self._machine.stage_elapsed(now)
            >= self._priority.max_green_seconds
        )

    def _demand_outside_phase(
        self, demand: Mapping[Movement, MovementDemand]
    ) -> dict[Movement, MovementDemand]:
        served = PHASE_MOVEMENTS[self._machine.phase]
        return {m: item for m, item in demand.items() if m not in served}

    def _build_safe_frame(self, now: float) -> SignalFrame:
        phase = self._machine.phase
        verdict = self._guard.check(PHASE_MOVEMENTS[phase] if phase else ())
        if not verdict.is_safe:
            logger.error("Unsafe signals blocked: %s", verdict.conflicts)
            self._machine.force_all_red(now)
        light = _ACTIVE_LIGHT.get(self._machine.stage, Light.RED)
        lights = {
            movement: light if movement in verdict.allowed else Light.RED
            for movement in ALL_MOVEMENTS
        }
        return SignalFrame(
            self._machine.stage, self._machine.phase, MappingProxyType(lights)
        )


def _green_movements(frame: SignalFrame) -> frozenset[Movement]:
    return frozenset(
        movement
        for movement, light in frame.lights.items()
        if light is Light.GREEN
    )
