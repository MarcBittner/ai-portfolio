"""Queueing model for a multi-tenant query pool, plus an independent discrete-event simulator.

Analytic side: M/M/c per pool (Erlang C). p99 latency is reported as p99 wait + p99 service,
which slightly over-estimates the true p99 of the sum, so a plan that passes is conservative.
The simulator shares no code with the formulas and is used to check them.
"""

from __future__ import annotations

import heapq
import math
import random

LN100 = math.log(100)
TIERS = {"gold": 2500.0, "silver": 4000.0, "bronze": 9000.0}
RANK = {"gold": 0, "silver": 1, "bronze": 2}


def erlang_c(c: int, a: float) -> float:
    """Probability an arrival has to wait; a = offered load in erlangs. 1.0 when unstable."""
    if a <= 0:
        return 0.0
    if a >= c:
        return 1.0
    b = 1.0
    for k in range(1, c + 1):
        b = a * b / (k + a * b)
    return b / (1 - (a / c) * (1 - b))


def p99_ms(c: int, lam: float, svc_s: float) -> float:
    """Conservative p99 latency in ms for c workers, lam queries/s, mean service svc_s seconds. inf if unstable."""
    if lam <= 0:
        return svc_s * LN100 * 1000
    a = lam * svc_s
    if c < 1 or a >= c:
        return math.inf
    pw = erlang_c(c, a)
    wait = 0.0 if pw <= 0.01 else math.log(pw / 0.01) / (c / svc_s - lam)
    return (wait + svc_s * LN100) * 1000


def mixed_service(tenants: list[dict]) -> tuple[float, float]:
    lam = math.fsum(t["qps"] for t in tenants)
    if lam <= 0:
        return 0.0, 0.1
    return lam, math.fsum(t["qps"] * t["svc"] for t in tenants) / lam


def shared_p99(tenants: list[dict], workers: int) -> dict[str, float]:
    """One FIFO pool: every tenant sees the same wait, plus its own service time."""
    lam, s = mixed_service(tenants)
    a = lam * s
    out = {}
    for t in tenants:
        if a >= workers:
            out[t["name"]] = math.inf
            continue
        pw = erlang_c(workers, a)
        wait = 0.0 if pw <= 0.01 else math.log(pw / 0.01) / (workers / s - lam)
        out[t["name"]] = (wait + t["svc"] * LN100) * 1000
    return out


def isolated_p99(tenants: list[dict], alloc: dict[str, int]) -> dict[str, float]:
    return {t["name"]: p99_ms(alloc.get(t["name"], 0), t["qps"], t["svc"]) for t in tenants}


def min_workers(t: dict, limit: int = 200) -> int | None:
    """Smallest dedicated pool that meets this tenant's p99 target, or None within limit."""
    target = TIERS[t["tier"]]
    for c in range(max(1, math.floor(t["qps"] * t["svc"]) + 1), limit + 1):
        if p99_ms(c, t["qps"], t["svc"]) <= target:
            return c
    return None


def _quantile(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def simulate(tenants: list[dict], layout: dict, seed: int = 7, horizon_s: float = 240.0, warmup_s: float = 40.0) -> dict[str, float]:
    """Discrete-event run, FIFO, Poisson arrivals, exponential service. layout is
    {"mode": "shared", "workers": N} or {"mode": "isolated", "alloc": {tenant: workers}}."""
    rng = random.Random(seed)
    events = []
    for t in tenants:
        if t["qps"] <= 0:
            continue
        clock = 0.0
        while True:
            clock += rng.expovariate(t["qps"])
            if clock > horizon_s:
                break
            events.append((clock, t["name"], rng.expovariate(1 / t["svc"])))
    events.sort()
    lat: dict[str, list[float]] = {t["name"]: [] for t in tenants}
    shared = layout["mode"] == "shared"
    pools = {"*": [0.0] * layout["workers"]} if shared else {n: [0.0] * c for n, c in layout["alloc"].items()}
    for h in pools.values():
        heapq.heapify(h)
    for arr, name, svc in events:
        heap = pools["*"] if shared else pools.get(name)
        if not heap:
            continue
        start = max(arr, heapq.heappop(heap))
        done = start + svc
        heapq.heappush(heap, done)
        if arr >= warmup_s:
            lat[name].append((done - arr) * 1000)
    return {n: (_quantile(v, 0.99) if len(v) >= 50 else math.nan) for n, v in lat.items()}
