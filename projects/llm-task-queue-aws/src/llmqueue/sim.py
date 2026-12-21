from __future__ import annotations

import heapq
import math
import random
from dataclasses import dataclass

from .queue import Queue

FARGATE_VCPU_HOUR = 0.04048
FARGATE_GB_HOUR = 0.004445
SQS_PER_MILLION = 0.40
WORKER_VCPU = 0.25
WORKER_GB = 0.5


@dataclass(frozen=True)
class SimParams:
    jobs: int = 500
    workers: int = 8
    visibility_timeout: float = 30.0
    max_receives: int = 3
    mean_seconds: float = 3.0
    failure_rate: float = 0.05
    poison_rate: float = 0.01
    seed: int = 7


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1)]


def run(p: SimParams) -> dict:
    rng = random.Random(p.seed)
    q = Queue(p.visibility_timeout, p.max_receives)
    poison = set()
    for i in range(p.jobs):
        q.send(f"j{i}", {}, 0.0)
        if rng.random() < p.poison_rate:
            poison.add(f"j{i}")
    sigma = 0.6
    mu = math.log(p.mean_seconds) - sigma * sigma / 2
    workers = [(0.0, w) for w in range(p.workers)]
    heapq.heapify(workers)
    deletes: list[tuple[float, str]] = []
    first_done: dict[str, float] = {}
    ledger: set[str] = set()
    raw_effects = 0
    busy = 0.0
    end = 0.0
    api_calls = 0
    while workers:
        t, w = heapq.heappop(workers)
        while deletes and deletes[0][0] <= t:
            q.delete(heapq.heappop(deletes)[1])
        m = q.receive(t)
        api_calls += 1
        if m is None:
            nv = q.next_visible_at()
            if nv is None:
                continue
            heapq.heappush(workers, (max(nv, t + 1e-6), w))
            continue
        svc = rng.lognormvariate(mu, sigma)
        fails = m.id in poison or rng.random() < p.failure_rate
        if fails:
            spent = svc * 0.3
        else:
            spent = svc
            raw_effects += 1
            ledger.add(m.id)
            first_done[m.id] = min(first_done.get(m.id, math.inf), t + svc)
            heapq.heappush(deletes, (t + svc, m.id))
            api_calls += 1
        busy += spent
        end = max(end, t + spent)
        heapq.heappush(workers, (t + spent, w))
    done = sorted(first_done.values())
    makespan = max(done) if done else 0.0
    dead = sum(1 for m in q.msgs.values() if m.state == "dead")
    redeliveries = sum(max(0, m.receives - 1) for m in q.msgs.values())
    hours = makespan / 3600
    compute = p.workers * hours * (WORKER_VCPU * FARGATE_VCPU_HOUR + WORKER_GB * FARGATE_GB_HOUR)
    sqs = api_calls / 1e6 * SQS_PER_MILLION
    return {
        "params": p.__dict__,
        "completed": len(first_done),
        "dead_lettered": dead,
        "redeliveries": redeliveries,
        "duplicate_executions": raw_effects - len(ledger),
        "effects_applied": len(ledger),
        "lost": p.jobs - len(first_done) - dead,
        "p50_seconds": round(percentile(done, 0.5), 2),
        "p95_seconds": round(percentile(done, 0.95), 2),
        "makespan_seconds": round(makespan, 1),
        "throughput_per_second": round(len(first_done) / makespan, 2) if makespan else 0.0,
        "worker_utilization": round(busy / (p.workers * end), 3) if end else 0.0,
        "estimated_cost_usd": round(compute + sqs, 4),
    }


def tune(p: SimParams) -> list[dict]:
    rows = []
    for factor in (0.5, 1, 3, 10, 20):
        vt = round(p.mean_seconds * factor, 1)
        r = run(SimParams(**{**p.__dict__, "visibility_timeout": vt}))
        rows.append({"visibility_timeout": vt, "redeliveries": r["redeliveries"], "duplicate_executions": r["duplicate_executions"], "dead_lettered": r["dead_lettered"], "p95_seconds": r["p95_seconds"], "makespan_seconds": r["makespan_seconds"]})
    return rows
