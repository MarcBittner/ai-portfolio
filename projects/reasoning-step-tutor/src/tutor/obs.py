"""Per-request spans (name, start offset, duration) and Prometheus-format counters."""
from __future__ import annotations

import threading
import time
from collections import defaultdict
from contextlib import contextmanager

_lock = threading.Lock()
COUNTERS: dict[tuple, float] = defaultdict(float)
BUCKETS = (0.05, 0.25, 1, 5, 20)
HIST: dict[str, list[int]] = defaultdict(lambda: [0] * (len(BUCKETS) + 1))
SUMS: dict[str, float] = defaultdict(float)


class Trace:
    def __init__(self):
        self.t0 = time.perf_counter()
        self.spans: list[dict] = []

    @contextmanager
    def span(self, name: str):
        s = time.perf_counter()
        try:
            yield
        finally:
            e = time.perf_counter()
            self.spans.append({"name": name, "start_ms": round((s - self.t0) * 1000, 1),
                               "ms": round((e - s) * 1000, 1)})


def count(name: str, **labels) -> None:
    with _lock:
        COUNTERS[(name, tuple(sorted(labels.items())))] += 1


def observe(route: str, seconds: float) -> None:
    with _lock:
        h = HIST[route]
        for i, b in enumerate(BUCKETS):
            if seconds <= b:
                h[i] += 1
        h[-1] += 1
        SUMS[route] += seconds


def render() -> str:
    out = []
    with _lock:
        for (name, labels), v in sorted(COUNTERS.items()):
            lab = ",".join(f'{k}="{val}"' for k, val in labels)
            out.append(f"tutor_{name}{{{lab}}} {v:g}")
        for route, h in sorted(HIST.items()):
            for b, n in zip(BUCKETS, h, strict=False):
                out.append(f'tutor_request_seconds_bucket{{route="{route}",le="{b}"}} {n}')
            out.append(f'tutor_request_seconds_bucket{{route="{route}",le="+Inf"}} {h[-1]}')
            out.append(f'tutor_request_seconds_sum{{route="{route}"}} {SUMS[route]:.4f}')
            out.append(f'tutor_request_seconds_count{{route="{route}"}} {h[-1]}')
    return "\n".join(out) + "\n"
