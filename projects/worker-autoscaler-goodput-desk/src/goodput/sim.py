"""One-second discrete simulation of a task queue, an autoscaled worker pool and durable retries."""

from __future__ import annotations

import heapq
import math
import random
from collections import deque
from dataclasses import dataclass, field

from .scenarios import Policy, Scenario

PRICE = {"cpu": 0.20, "gpu": 2.50}  # per worker-hour, on demand
REVENUE = {"cpu": 0.60, "gpu": 6.00}  # per useful slot-hour billed to tenants
SPOT_FACTOR = 0.35
OVERHEAD = {"container": 1.00, "sandbox": 1.05, "microvm": 1.08}
COLD_START = {"container": 45, "sandbox": 55, "microvm": 70}
WARM_RESUME = {"container": 8, "sandbox": 4, "microvm": 1}
SLOTS = {"none": 1, "partition": 2, "timeslice": 4}
SLOWDOWN = {"none": 1.0, "partition": 1.15, "timeslice": 1.5}
SCALE_EVERY = 5
IDLE_REAP = 60
HEARTBEAT_TIMEOUT = 10
CHECKPOINT_EVERY = 15


@dataclass
class Task:
    id: int
    tenant: int
    scheduled: int
    duration: int
    remaining: int
    attempt: int = 1
    started: int | None = None
    first_wait: int | None = None
    events: list = field(default_factory=list)


@dataclass
class Worker:
    id: int
    spot: bool
    ready_at: int
    running: dict = field(default_factory=dict)  # task id -> Task
    idle_since: int = 0
    alive: bool = True


def arrivals(sc: Scenario) -> dict[int, list[tuple[int, int]]]:
    rng = random.Random(sc.seed)
    out: dict[int, list[tuple[int, int]]] = {}
    acc = [0.0] * len(sc.tenants)
    for t in range(sc.horizon):
        for i, tn in enumerate(sc.tenants):
            rate = tn.rate * (tn.burst[2] if tn.burst and tn.burst[0] <= t < tn.burst[1] else 1.0)
            acc[i] += rate
            while acc[i] >= 1:
                acc[i] -= 1
                out.setdefault(t, []).append((i, max(1, round(tn.duration * rng.uniform(0.7, 1.3)))))
    return out


def _p95(values: list[int]) -> int:
    if not values:
        return 0
    s = sorted(values)
    return s[min(len(s) - 1, math.ceil(0.95 * len(s)) - 1)]


def simulate(sc: Scenario, p: Policy) -> dict:
    slots = SLOTS[p.sharing]
    incoming = arrivals(sc)
    queues: list[deque[Task]] = [deque() for _ in sc.tenants]
    running = [0] * len(sc.tenants)
    cap = max(1, int(p.tenant_cap * p.max_workers * slots))
    workers: list[Worker] = []
    warm: list[int] = []  # ready_at of paused, pre-booted workers
    finishes: list[tuple[int, int, int]] = []
    retries: list[tuple[int, int, Task]] = []
    lost: list[tuple[int, int, Task]] = []
    by_id: dict[int, Worker] = {}
    wid = tid = completed = retried = 0
    busy_s = paid_s = useful_s = wasted_s = 0.0
    cost = 0.0
    waits: list[list[int]] = [[] for _ in sc.tenants]
    traced: Task | None = None
    longest: Task | None = None
    series = []
    price = PRICE[sc.kind] * OVERHEAD[p.isolation] / 3600

    def add_worker(t: int, delay: int) -> None:
        nonlocal wid
        wid += 1
        spot_now = sum(1 for w in workers if w.spot)
        w = Worker(wid, spot_now < p.spot_share * (len(workers) + 1), t + delay, idle_since=t + delay)
        workers.append(w)
        by_id[w.id] = w

    for _ in range(p.min_workers):
        add_worker(0, 0)
    warm = [0] * p.warm_pool

    for t in range(sc.horizon):
        for i, dur in incoming.get(t, []):
            tid += 1
            dur = round(dur * SLOWDOWN[p.sharing])
            task = Task(tid, i, t, dur, dur)
            task.events.append((t, "ActivityScheduled", sc.tenants[i].name))
            queues[i].append(task)

        while finishes and finishes[0][0] <= t:
            _, task_id, worker_id = heapq.heappop(finishes)
            w = by_id[worker_id]
            task = w.running.pop(task_id, None) if w.alive else None
            if task is None:
                continue
            running[task.tenant] -= 1
            completed += 1
            useful_s += task.duration / SLOWDOWN[p.sharing]
            task.events.append((t, "ActivityCompleted", f"attempt {task.attempt} on worker {w.id}"))
            if not w.running:
                w.idle_since = t

        for when, share in sc.reclaims:
            if when != t:
                continue
            spot = [w for w in workers if w.spot]
            for w in spot[: math.ceil(share * len(spot))]:
                w.alive = False
                for task in w.running.values():
                    running[task.tenant] -= 1
                    elapsed = t - task.started
                    saved = (elapsed // CHECKPOINT_EVERY) * CHECKPOINT_EVERY if p.checkpoint else 0
                    task.remaining -= saved
                    wasted_s += elapsed - saved
                    task.events.append((t, "WorkerLost", f"spot reclaim of worker {w.id} after {elapsed}s of work"))
                    task.events.append((t + HEARTBEAT_TIMEOUT, "HeartbeatTimeout", f"no heartbeat for {HEARTBEAT_TIMEOUT}s; last checkpoint {saved}s"))
                    retried += 1
                    heapq.heappush(lost, (t + HEARTBEAT_TIMEOUT, task.id, task))
                    if traced is None or task.duration > traced.duration:
                        traced = task
                w.running.clear()
            workers = [w for w in workers if w.alive]

        while lost and lost[0][0] <= t:
            _, task_id, task = heapq.heappop(lost)
            backoff = min(2 ** (task.attempt - 1), 30)
            task.attempt += 1
            task.events.append((t, "RetryBackoff", f"{backoff}s before attempt {task.attempt}"))
            heapq.heappush(retries, (t + backoff, task_id, task))
        while retries and retries[0][0] <= t:
            _, _, task = heapq.heappop(retries)
            queues[task.tenant].appendleft(task)

        free = [w for w in workers if w.ready_at <= t and len(w.running) < slots]
        free.sort(key=lambda w: len(w.running), reverse=True)
        for w in free:
            while len(w.running) < slots:
                eligible = [i for i, q in enumerate(queues) if q and running[i] < cap]
                if not eligible:
                    break
                i = min(eligible, key=lambda k: (queues[k][0].scheduled, queues[k][0].id))
                task = queues[i].popleft()
                task.started = t
                if task.first_wait is None:
                    task.first_wait = t - task.scheduled
                    waits[i].append(task.first_wait)
                    if longest is None or task.first_wait > longest.first_wait:
                        longest = task
                resume = ""
                if task.attempt > 1:
                    resume = f", resumes from checkpoint with {task.remaining}s left" if task.remaining < task.duration else ", restarts from zero"
                task.events.append((t, "ActivityStarted", f"attempt {task.attempt} on {'spot' if w.spot else 'on-demand'} worker {w.id}{resume}"))
                w.running[task.id] = task
                running[i] += 1
                heapq.heappush(finishes, (t + task.remaining, task.id, w.id))

        backlog = sum(min(len(q), max(0, cap - running[i])) for i, q in enumerate(queues))
        if t % SCALE_EVERY == 0:
            occupied = sum(1 for w in workers if w.running)
            desired = occupied + math.ceil(backlog / (p.backlog_per_worker * slots))
            desired = max(p.min_workers, min(p.max_workers, desired))
            pending = desired - len(workers)
            while pending > 0:
                if warm and warm[0] <= t:
                    warm.pop(0)
                    add_worker(t, WARM_RESUME[p.isolation])
                else:
                    add_worker(t, COLD_START[p.isolation])
                pending -= 1
            if pending < 0:
                idle = [w for w in workers if not w.running and w.ready_at <= t and t - w.idle_since >= IDLE_REAP]
                for w in idle[: -pending]:
                    w.alive = False
                workers = [w for w in workers if w.alive]
            warm.extend([t + COLD_START[p.isolation]] * max(0, min(p.warm_pool - len(warm), p.max_workers - len(workers) - len(warm))))

        busy = sum(len(w.running) for w in workers)
        busy_s += busy
        paid_s += (len(workers) + len(warm)) * slots
        cost += sum(price * (SPOT_FACTOR if w.spot else 1.0) for w in workers) + len(warm) * price
        if t % 10 == 0:
            series.append({"t": t, "workers": len(workers), "warm": len(warm), "queued": sum(len(q) for q in queues), "busy": busy})

    for i, q in enumerate(queues):
        waits[i].extend(sc.horizon - task.scheduled for task in q if task.first_wait is None)
    tenants = [{"name": tn.name, "trusted": tn.trusted, "slo": tn.slo, "p95_wait": _p95(waits[i]), "met": _p95(waits[i]) <= tn.slo,
                "backlog_at_end": len(queues[i])} for i, tn in enumerate(sc.tenants)]
    revenue = useful_s / 3600 * REVENUE[sc.kind]
    focus = traced or longest
    return {
        "tenants": tenants,
        "slo_met": sum(x["met"] for x in tenants),
        "completed": completed,
        "retried": retried,
        "goodput_pct": round(100 * useful_s / paid_s, 1) if paid_s else 0.0,
        "utilization_pct": round(100 * busy_s / paid_s, 1) if paid_s else 0.0,
        "wasted_task_seconds": round(wasted_s),
        "cost": round(cost, 3),
        "cost_per_1k_tasks": round(1000 * cost / completed, 3) if completed else 0.0,
        "margin_pct": round(100 * (revenue - cost) / revenue, 1) if revenue else 0.0,
        "peak_workers": max((s["workers"] for s in series), default=0),
        "series": series,
        "trace": {"task": focus.id, "tenant": sc.tenants[focus.tenant].name, "attempts": focus.attempt,
                  "events": [{"t": a, "event": b, "detail": c} for a, b, c in focus.events]} if focus else None,
    }
