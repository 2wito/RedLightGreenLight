"""A clock that can run faster than real time. Used only by the demo."""

from traffic_controller.shared.clock import Clock

MAX_SPEED = 10


class DemoClock:
    def __init__(self, source: Clock) -> None:
        self._source = source
        self._speed = 1
        self._changed_at = source.now()  # in the time of the source
        self._shown_then = self._changed_at  # in the time of this clock

    @property
    def speed(self) -> int:
        return self._speed

    @speed.setter
    def speed(self, speed: int) -> None:
        if not 1 <= speed <= MAX_SPEED:
            raise ValueError(f"speed must be between 1 and {MAX_SPEED}")
        self._shown_then = self.now()
        self._changed_at = self._source.now()
        self._speed = speed

    def now(self) -> float:
        passed = self._source.now() - self._changed_at
        return self._shown_then + passed * self._speed

    async def sleep(self, seconds: float) -> None:
        await self._source.sleep(seconds / self._speed)
