"""What the dashboard shows: only what this running instance actually served."""

from __future__ import annotations

import threading
from collections import Counter, deque

SURFACES = ("dashboard", "extension", "api")


def percentile(values: list[float], pct: int) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[max(0, -(-pct * len(ordered) // 100) - 1)], 1)


class Stats:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.requests: deque = deque(maxlen=500)
        self.open: dict[str, str] = {}
        self.counts: Counter = Counter()
        self.by_kind: Counter = Counter()
        self._next = 0

    def request(self, endpoint: str, surface: str, ms: float, redactions: int = 0) -> None:
        with self.lock:
            self.requests.append({"endpoint": endpoint, "surface": surface if surface in SURFACES else "api", "ms": ms})
            self.counts["redactions"] += redactions

    def offer(self, kind: str) -> str:
        with self.lock:
            self._next += 1
            sid = f"s{self._next}"
            self.open[sid] = kind
            if len(self.open) > 2000:
                self.open.pop(next(iter(self.open)))
            self.counts["offered"] += 1
            return sid

    def feedback(self, sid: str, accepted: bool) -> bool:
        with self.lock:
            kind = self.open.pop(sid, None)
            if kind is None:
                return False
            self.counts["accepted" if accepted else "dismissed"] += 1
            if accepted:
                self.by_kind[kind] += 1
            return True

    def snapshot(self) -> dict:
        with self.lock:
            rows = list(self.requests)
            decided = self.counts["accepted"] + self.counts["dismissed"]
            latency = {}
            for name in ("complete", "edits", "model"):
                values = [r["ms"] for r in rows if r["endpoint"] == name]
                latency[name] = {"requests": len(values), "p50_ms": percentile(values, 50), "p95_ms": percentile(values, 95)}
            return {
                "offered": self.counts["offered"], "accepted": self.counts["accepted"], "dismissed": self.counts["dismissed"],
                "accept_rate_pct": round(100 * self.counts["accepted"] / decided) if decided else None,
                "redactions": self.counts["redactions"], "accepted_by_kind": dict(self.by_kind),
                "by_surface": dict(Counter(r["surface"] for r in rows)), "latency": latency,
            }
