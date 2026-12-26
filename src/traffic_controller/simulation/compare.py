"""Smart control against the fixed cycle, on exactly the same traffic.

Run with: python -m traffic_controller.simulation.compare
"""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

from traffic_controller.domains.control.controller import TrafficController
from traffic_controller.domains.control.models import ControlMode, SignalFrame
from traffic_controller.domains.control.settings import ControlSettings
from traffic_controller.domains.intersection.safety_guard import SafetyGuard
from traffic_controller.simulation.profiles import PROFILES, Flows
from traffic_controller.simulation.traffic import Road, generate_arrivals


@dataclass(frozen=True)
class Result:
    vehicles: int
    average_wait: float
    longest_wait: float
    still_waiting: int


class _NoSignals:
    """The simulation reads the frame returned by each tick instead."""

    def apply(self, frame: SignalFrame) -> None:
        pass


def simulate(
    flows: Flows,
    mode: ControlMode,
    seconds: int,
    seed: int,
    settings: ControlSettings = ControlSettings(),
) -> Result:
    road = Road(generate_arrivals(flows, seconds, seed))
    controller = TrafficController(_NoSignals(), SafetyGuard(), settings, now=0)
    for now in range(seconds + 1):
        road.admit(now)
        # Without vehicle counts the controller runs its fixed cycle.
        counts = road.queue_lengths() if mode is ControlMode.SMART else None
        road.release(controller.tick(counts, now).lights, now)
    still_waiting = sum(road.queue_lengths().values())
    return summarize(road.all_waits(seconds), still_waiting)


def summarize(waits: Sequence[float], still_waiting: int) -> Result:
    return Result(
        vehicles=len(waits),
        average_wait=fmean(waits) if waits else 0,
        longest_wait=max(waits, default=0),
        still_waiting=still_waiting,
    )


def average_over_seeds(
    flows: Flows, mode: ControlMode, seconds: int, seeds: Sequence[int]
) -> Result:
    """The average of several runs, but the single longest wait of them all."""
    results = [simulate(flows, mode, seconds, seed) for seed in seeds]
    return Result(
        vehicles=round(fmean(r.vehicles for r in results)),
        average_wait=fmean(r.average_wait for r in results),
        longest_wait=max(r.longest_wait for r in results),
        still_waiting=round(fmean(r.still_waiting for r in results)),
    )


def main() -> None:
    seconds, seeds = 3600, range(5)
    print(f"{len(seeds)} runs of one hour. Waits are in seconds.\n")
    print(f"{'profile':<18}{'mode':<7}{'average':>8}{'longest':>9}{'queued':>8}")
    for name, flows in PROFILES.items():
        for mode in (ControlMode.FIXED, ControlMode.SMART):
            result = average_over_seeds(flows, mode, seconds, seeds)
            print(
                f"{name:<18}{mode.value:<7}{result.average_wait:>8.1f}"
                f"{result.longest_wait:>9.0f}{result.still_waiting:>8}"
            )


if __name__ == "__main__":
    main()
