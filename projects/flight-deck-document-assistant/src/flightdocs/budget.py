"""Daily token budget for model calls: warn at 80 %, stop calling the model at 100 %. Cited passages never depend on it."""

import math
import os
import threading
from datetime import UTC, datetime

WARN_AT = 0.8
# Reference price per million tokens, used to show what the calls would cost on a hosted model.
PRICE_IN, PRICE_OUT = 3.0, 15.0


def estimate(text: str) -> int:
    return math.ceil(len(text) / 4)


class Budget:
    def __init__(self, limit: int | None = None):
        self.limit = limit or int(os.environ.get("TOKEN_BUDGET", "6000"))
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.day = self._today()
            self.tokens_in = self.tokens_out = self.calls = self.blocked = 0
            self.alarms: list[dict] = []

    @staticmethod
    def _today() -> str:
        return datetime.now(UTC).date().isoformat()

    @property
    def used(self) -> int:
        return self.tokens_in + self.tokens_out

    def _alarm(self, level: str, text: str) -> None:
        if not any(a["level"] == level for a in self.alarms):
            self.alarms.append({"level": level, "text": text, "at": datetime.now(UTC).strftime("%H:%M:%S UTC")})

    def reserve(self, tokens_in: int, max_out: int) -> bool:
        """Reserve the worst case before the call, so concurrent calls cannot pass the limit together."""
        if self._today() != self.day:
            self.reset()
        with self._lock:
            if self.used + tokens_in + max_out > self.limit:
                self.blocked += 1
                self._alarm("stop", f"Budget stop: a call needing up to {tokens_in + max_out} tokens was blocked with {self.limit - self.used} left.")
                return False
            self.calls += 1
            self.tokens_in += tokens_in
            self.tokens_out += max_out
            self._check_warn()
            return True

    def settle(self, max_out: int, actual_out: int) -> None:
        with self._lock:
            self.tokens_out += min(actual_out, max_out) - max_out

    def cancel(self, tokens_in: int, max_out: int) -> None:
        with self._lock:
            self.calls -= 1
            self.tokens_in -= tokens_in
            self.tokens_out -= max_out

    def _check_warn(self) -> None:
        if self.used >= WARN_AT * self.limit:
            self._alarm("warn", f"Budget warning: {self.used} of {self.limit} tokens used today ({self.used / self.limit:.0%}).")

    def state(self) -> dict:
        share = self.used / self.limit
        status = "stopped" if any(a["level"] == "stop" for a in self.alarms) else "warning" if share >= WARN_AT else "ok"
        cost = (self.tokens_in * PRICE_IN + self.tokens_out * PRICE_OUT) / 1_000_000
        return {"limit": self.limit, "used": self.used, "share": round(share, 3), "status": status, "calls": self.calls, "blocked": self.blocked,
                "tokens_in": self.tokens_in, "tokens_out": self.tokens_out, "reference_cost_usd": round(cost, 4), "alarms": list(self.alarms), "day": self.day}


BUDGET = Budget()
