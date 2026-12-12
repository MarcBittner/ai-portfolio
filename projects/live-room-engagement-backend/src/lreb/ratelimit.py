from __future__ import annotations

import time
from collections.abc import Callable


class TokenBuckets:
    """Per-key token bucket. In-process; a multi-node deployment would hold the same state in Redis."""

    def __init__(self, capacity: float = 10, refill_per_s: float = 5, clock: Callable[[], float] = time.monotonic):
        self.capacity, self.rate, self.clock = capacity, refill_per_s, clock
        self._b: dict[tuple, tuple[float, float]] = {}

    def allow(self, key: tuple) -> tuple[bool, float]:
        now = self.clock()
        tokens, last = self._b.get(key, (self.capacity, now))
        tokens = min(self.capacity, tokens + (now - last) * self.rate)
        if tokens >= 1:
            self._b[key] = (tokens - 1, now)
            return True, 0.0
        self._b[key] = (tokens, now)
        return False, (1 - tokens) / self.rate
