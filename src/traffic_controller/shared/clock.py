"""Time in seconds, for measuring how long things take."""

import time
from typing import Protocol


class Clock(Protocol):
    def now(self) -> float: ...


class SystemClock:
    """Monotonic, so changing the computer's time does not affect it."""

    def now(self) -> float:
        return time.monotonic()
