"""Money spent per visitor. The check and the reservation happen under one lock, before any model call."""
from __future__ import annotations

import threading
from collections import OrderedDict

# US dollars per million tokens, the Sonnet line of the public price list.
PRICE_IN, PRICE_OUT = 2.00, 10.00
PRICE_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
PRICE_READ_ON = "2026-12-31"
MAX_VISITORS = 500


def cost(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * PRICE_IN + output_tokens * PRICE_OUT) / 1_000_000


class Ledger:
    def __init__(self):
        self._spent: OrderedDict[str, float] = OrderedDict()
        self._lock = threading.Lock()

    def spent(self, visitor: str) -> float:
        with self._lock:
            return self._spent.get(visitor, 0.0)

    def reserve(self, visitor: str, amount: float, limit: float) -> bool:
        with self._lock:
            used = self._spent.get(visitor, 0.0)
            if used + amount > limit + 1e-12:
                return False
            self._spent[visitor] = used + amount
            self._spent.move_to_end(visitor)
            while len(self._spent) > MAX_VISITORS:
                self._spent.popitem(last=False)
            return True

    def settle(self, visitor: str, reserved: float, actual: float) -> None:
        with self._lock:
            if visitor in self._spent:
                self._spent[visitor] = max(0.0, self._spent[visitor] - reserved + actual)

    def reset(self, visitor: str) -> None:
        with self._lock:
            self._spent.pop(visitor, None)
