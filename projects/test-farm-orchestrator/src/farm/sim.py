"""Discrete-event scheduler simulation. FIFO queue per pool; a new worker boots only when
a session would otherwise wait and the pool is below max_workers."""

from __future__ import annotations

import heapq

from farm.data import (
    HOURS_PER_MONTH,
    IDLE_TAIL_S,
    RUNS_PER_MONTH,
    SPOT_DISCOUNT,
    Pool,
    workload,
)

INF = 1 << 60


def pct(sorted_vals: list[int], q: float) -> int:
    if not sorted_vals:
        return 0
    rank = -(-int(q * 100) * len(sorted_vals) // 100)
    return sorted_vals[max(rank, 1) - 1]


def rate_per_s(pool: Pool) -> float:
    spot = pool.spot_share if pool.spot_ok else 0.0
    return pool.price_hr * (1 - spot * SPOT_DISCOUNT) / 3600


def simulate(pool: Pool, salt: int | None = None) -> dict:
    jobs = workload(pool, salt if salt is not None else sum(map(ord, pool.name)))
    slots: list[tuple[int, int]] = []
    worker_start: list[int] = []
    last_end: list[int] = []
    for w in range(min(pool.warm_min, pool.max_workers)):
        worker_start.append(0)
        last_end.append(0)
        slots += [(0, w)] * pool.slots_per_worker
    heapq.heapify(slots)
    waits, busy, boots = [], 0, 0
    for arrival, dur in jobs:
        free_at, w = slots[0] if slots else (INF, -1)
        if free_at <= arrival:
            start = arrival
            heapq.heapreplace(slots, (start + dur, w))
        else:
            ready = arrival + pool.cold_start_s
            if len(worker_start) < pool.max_workers and ready < free_at:
                boots += 1
                w = len(worker_start)
                worker_start.append(arrival)
                last_end.append(0)
                start = ready
                for _ in range(pool.slots_per_worker - 1):
                    heapq.heappush(slots, (ready, w))
                heapq.heappush(slots, (start + dur, w))
            elif slots:
                start = free_at
                heapq.heapreplace(slots, (start + dur, w))
            else:
                raise ValueError(f"{pool.name} cannot run sessions: max_workers is 0")
        last_end[w] = max(last_end[w], start + dur)
        waits.append(start - arrival)
        busy += dur
    makespan = max(last_end) if last_end else 0
    billed = 0
    warm = min(pool.warm_min, pool.max_workers)
    for w, began in enumerate(worker_start):
        end = makespan if w < warm else last_end[w] + IDLE_TAIL_S
        billed += max(end, began) - began
    run_billed = sum(
        (last_end[w] + IDLE_TAIL_S) - worker_start[w] for w in range(warm, len(worker_start)))
    always_on_s = warm * HOURS_PER_MONTH * 3600
    month_billed = always_on_s + run_billed * RUNS_PER_MONTH
    month_busy = busy * RUNS_PER_MONTH
    boot_s = boots * pool.cold_start_s
    waits_sorted = sorted(waits)
    return {
        "pool": pool.name,
        "sessions": len(jobs),
        "workers_used": len(worker_start),
        "boots": boots,
        "boot_seconds": boot_s,
        "wait_p50_s": pct(waits_sorted, 0.50),
        "wait_p95_s": pct(waits_sorted, 0.95),
        "makespan_s": makespan,
        "busy_s": busy,
        "billed_worker_s": billed,
        "utilization": round(month_busy / (month_billed * pool.slots_per_worker), 3)
        if month_billed else 0.0,
        "cold_tax": round(boot_s / billed, 3) if billed else 0.0,
        "cost_run_usd": round(billed * rate_per_s(pool), 2),
        "cost_month_usd": round(month_billed * rate_per_s(pool), 2),
    }


def simulate_all(pools: list[Pool]) -> dict:
    per = [simulate(p) for p in pools]
    return {"pools": per, "sessions": sum(r["sessions"] for r in per),
            "cost_month_usd": round(sum(r["cost_month_usd"] for r in per), 2),
            "makespan_s": max(r["makespan_s"] for r in per)}

