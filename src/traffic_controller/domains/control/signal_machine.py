"""Moves between phases only through yellow and all-red."""

from traffic_controller.domains.control.models import SignalTimings, Stage
from traffic_controller.domains.intersection.phases import Phase


class SignalMachine:
    """Time is passed in, so the machine never reads a clock by itself."""

    def __init__(self, timings: SignalTimings, now: float) -> None:
        self._timings = timings
        self._stage = Stage.ALL_RED
        self._stage_started = now
        # The lights may have been green a moment ago, before a restart.
        self._clearance = self._full_clearance
        self._phase: Phase | None = None
        self._planned_green = 0.0
        self._next: tuple[Phase, float] | None = None

    @property
    def _full_clearance(self) -> float:
        """All-red time that also makes up for a yellow that was not shown."""
        return self._timings.yellow_seconds + self._timings.all_red_seconds

    @property
    def stage(self) -> Stage:
        return self._stage

    @property
    def phase(self) -> Phase | None:
        """The phase shown in green or yellow. None while all is red."""
        return self._phase

    @property
    def next_phase(self) -> Phase | None:
        return self._next[0] if self._next else None

    @property
    def needs_phase(self) -> bool:
        return self._stage is Stage.ALL_RED and self._next is None

    def stage_elapsed(self, now: float) -> float:
        return now - self._stage_started

    def is_green_finished(self, now: float) -> bool:
        return (
            self._stage is Stage.GREEN
            and self.stage_elapsed(now) >= self._planned_green
        )

    def can_close(self, now: float) -> bool:
        """True once a green has been open for the minimum time."""
        return (
            self._stage is Stage.GREEN
            and self.stage_elapsed(now) >= self._timings.min_green_seconds
        )

    def change_to(self, phase: Phase, green_seconds: float, now: float) -> None:
        """Plan the next phase. If a phase is green, start closing it."""
        if self._stage is Stage.GREEN:
            self._check_can_close(phase, now)
            self._enter(Stage.YELLOW, now)
        self._next = (phase, green_seconds)

    def tick(self, now: float) -> None:
        """Advance one stage at most, so a late tick cannot skip any."""
        elapsed = self.stage_elapsed(now)
        if self._stage is Stage.YELLOW:
            if elapsed >= self._timings.yellow_seconds:
                self._phase = None
                self._clearance = self._timings.all_red_seconds
                self._enter(Stage.ALL_RED, now)
        elif self._stage is Stage.ALL_RED and self._next is not None:
            if elapsed >= self._clearance:
                self._open_next(now)

    def force_all_red(self, now: float) -> None:
        """Emergency stop: skips yellow, so all-red lasts longer."""
        self._phase = None
        self._next = None
        self._clearance = self._full_clearance
        self._enter(Stage.ALL_RED, now)

    def _check_can_close(self, next_phase: Phase, now: float) -> None:
        if next_phase is self._phase:
            raise ValueError(f"{next_phase.value} is already green")
        if not self.can_close(now):
            raise ValueError("minimum green time has not passed")

    def _open_next(self, now: float) -> None:
        self._phase, green_seconds = self._next
        self._planned_green = max(
            green_seconds, self._timings.min_green_seconds
        )
        self._next = None
        self._enter(Stage.GREEN, now)

    def _enter(self, stage: Stage, now: float) -> None:
        self._stage = stage
        self._stage_started = now
