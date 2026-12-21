import threading
import time
from collections import deque

LATENCY_BUDGET_MS = 150.0
ERROR_RATE_MAX = 0.05
WINDOW = 500


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]


class Metrics:
    def __init__(self, clock=time.time) -> None:
        self.clock = clock
        self.lock = threading.Lock()
        self.latency: dict[str, deque] = {}
        self.requests: dict[str, int] = {}
        self.errors: dict[str, int] = {}
        self.fallbacks = 0
        self.fallback_last: float | None = None

    def record(self, route: str, ms: float, ok: bool) -> None:
        with self.lock:
            self.latency.setdefault(route, deque(maxlen=WINDOW)).append(ms)
            self.requests[route] = self.requests.get(route, 0) + 1
            if not ok:
                self.errors[route] = self.errors.get(route, 0) + 1

    def fallback(self) -> None:
        with self.lock:
            self.fallbacks += 1
            self.fallback_last = self.clock()

    def snapshot(self) -> dict:
        with self.lock:
            routes = {}
            for r, lat in self.latency.items():
                vals = list(lat)
                routes[r] = {"requests": self.requests[r], "errors": self.errors.get(r, 0),
                             "p50_ms": round(percentile(vals, 50), 2), "p95_ms": round(percentile(vals, 95), 2)}
            return {"routes": routes, "fallbacks": self.fallbacks, "latency_budget_ms": LATENCY_BUDGET_MS}


def alerts(snap: dict, quarantined: int, accepted: int, search_up: bool) -> list[dict]:
    out = []
    if not search_up:
        out.append({"severity": "critical", "name": "search index down",
                    "detail": "queries are being answered from the relational store",
                    "runbook": "Check the index process, then restore it with the fault switch or by rebuilding postings from the docs table."})
    for r, v in snap["routes"].items():
        if v["requests"] >= 5 and v["errors"] / v["requests"] > ERROR_RATE_MAX:
            out.append({"severity": "high", "name": f"error rate on {r}",
                        "detail": f"{v['errors']} of {v['requests']} requests failed",
                        "runbook": "Read the structured error body for the request id, then reproduce with the same input."})
        if v["requests"] >= 5 and v["p95_ms"] > snap["latency_budget_ms"]:
            out.append({"severity": "medium", "name": f"p95 over budget on {r}",
                        "detail": f"p95 {v['p95_ms']} ms against a {snap['latency_budget_ms']:.0f} ms budget",
                        "runbook": "Compare strategies for the slow query: a post-filter ranking or a full scan is the usual cause."})
    if snap["fallbacks"]:
        out.append({"severity": "medium", "name": "degraded answers served",
                    "detail": f"{snap['fallbacks']} answers fell back to relational ordering",
                    "runbook": "Results are correct but ranked by citations, not relevance. Fix the index, then confirm fallbacks stop growing."})
    total = quarantined + accepted
    if quarantined:
        out.append({"severity": "medium", "name": "records quarantined at ingestion",
                    "detail": f"{quarantined} of {total} received records failed validation",
                    "runbook": "Open the quarantine list: each row carries the reason. Fix the producer, then re-send the batch (upserts are idempotent)."})
    return out
