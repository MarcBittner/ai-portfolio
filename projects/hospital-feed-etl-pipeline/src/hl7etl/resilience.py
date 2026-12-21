from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


class TokenBucket:
    """Async token bucket; clock and sleep are injectable so tests need no real waiting."""

    def __init__(
        self,
        rate: float,
        burst: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.rate, self.burst, self._clock, self._sleep = rate, float(burst), clock, sleep
        self._tokens = float(burst)
        self._last = clock()
        self._lock = asyncio.Lock()
        self.waited = 0.0

    async def acquire(self) -> None:
        async with self._lock:
            while True:
                now = self._clock()
                self._tokens = min(self.burst, self._tokens + (now - self._last) * self.rate)
                self._last = now
                if self._tokens >= 1:
                    self._tokens -= 1
                    return
                need = (1 - self._tokens) / self.rate
                self.waited += need
                await self._sleep(need)


async def with_retries(
    op: Callable[[], Awaitable[T]],
    retry_on: tuple[type[BaseException], ...],
    attempts: int = 5,
    base: float = 0.05,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    on_retry: Callable[[int, BaseException], None] | None = None,
) -> T:
    for n in range(1, attempts + 1):
        try:
            return await op()
        except retry_on as exc:
            if n == attempts:
                raise
            if on_retry:
                on_retry(n, exc)
            await sleep(base * 2 ** (n - 1))
    raise AssertionError("unreachable")
