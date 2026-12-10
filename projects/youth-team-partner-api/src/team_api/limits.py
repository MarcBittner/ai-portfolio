"""Per-install token bucket: a burst of 10, then 30 requests a minute."""

from __future__ import annotations

import math

CAPACITY = 10
PER_SECOND = 0.5


class Bucket:
    def __init__(self, now: float) -> None:
        self.tokens = float(CAPACITY)
        self.at = now

    def take(self, now: float) -> tuple[bool, int]:
        """(allowed, seconds until the next request would be allowed)."""
        self.tokens = min(CAPACITY, self.tokens + (now - self.at) * PER_SECOND)
        self.at = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True, 0
        return False, math.ceil((1 - self.tokens) / PER_SECOND)


def burst(n: int, spacing: float = 0.1) -> dict:
    """n requests from one install, spacing seconds apart, against a fresh bucket."""
    b = Bucket(0.0)
    rows = []
    for i in range(n):
        ok, retry = b.take(i * spacing)
        rows.append({"n": i + 1, "at": round(i * spacing, 1),
                     "status": 200 if ok else 429, "retry_after": retry})
    return {"sent": n, "ok": sum(r["status"] == 200 for r in rows),
            "limited": sum(r["status"] == 429 for r in rows), "rows": rows,
            "policy": f"burst of {CAPACITY}, then {int(PER_SECOND * 60)} per minute per install"}
