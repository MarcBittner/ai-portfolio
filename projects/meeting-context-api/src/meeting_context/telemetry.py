from __future__ import annotations

import statistics
from collections import Counter, deque


class Telemetry:
    def __init__(self) -> None:
        self.requests: Counter[str] = Counter()
        self.sources: Counter[str] = Counter()
        self.latency: deque[float] = deque(maxlen=500)
        self.rejected = 0

    def request(self, route: str, status: int, ms: float) -> None:
        self.requests[f"{route} {status}"] += 1
        self.latency.append(ms)

    def report(self) -> dict:
        ordered = sorted(self.latency)
        return {"requests": dict(sorted(self.requests.items())), "extractions_by_source": dict(self.sources), "model_items_rejected": self.rejected,
                "latency_ms": {"p50": round(statistics.median(ordered), 1), "p95": round(ordered[int(0.95 * (len(ordered) - 1))], 1)} if ordered else None}
