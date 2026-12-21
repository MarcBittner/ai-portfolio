from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .builds import Build

PAGE = 4096
PHASES = ["page_copy", "dirty_sync", "device_state", "mmu_lock_stall"]
PHASE_PATH = {
    "page_copy": "migration thread send loop (network / memcpy bound)",
    "dirty_sync": "kvm_vm_ioctl_get_dirty_log scan of the memslot bitmap",
    "device_state": "vfio device state save at stop-and-copy",
    "mmu_lock_stall": "write-protect pass holding mmu_lock against vCPU faults",
}


@dataclass(frozen=True)
class Workload:
    id: str
    title: str
    mem_gib: float
    bw_mbps: float
    dirty_mbps: float
    hot_gib: float
    downtime_limit_ms: float
    why: str


WORKLOADS = [
    Workload("idle", "Idle guest, 8 GiB", 8, 9000, 40, 0.1, 300,
             "Baseline: the migration should converge in one or two rounds."),
    Workload("db", "Database guest, 32 GiB", 32, 9000, 1800, 4, 300,
             "Large memory and a steady write set: dirty sync cost dominates the tail."),
    Workload("gpu", "GPU inference guest, 64 GiB", 64, 12000, 3500, 8, 300,
             "Dirty rate close to link speed: convergence is marginal."),
]
BY_ID = {w.id: w for w in WORKLOADS}


def migrate_once(w: Workload, b: Build, rng: random.Random) -> dict:
    total_pages = w.mem_gib * (1 << 30) / PAGE
    bw = w.bw_mbps * 1e6 / 8 / PAGE
    dirty = w.dirty_mbps * 1e6 / 8 / PAGE
    hot = w.hot_gib * (1 << 30) / PAGE
    phases = dict.fromkeys(PHASES, 0.0)
    pending, rounds = total_pages, 0
    while True:
        rounds += 1
        copy_s = pending / bw
        sync_ms = b.sync_ms_per_gib * w.mem_gib * rng.uniform(0.85, 1.25)
        stall_ms = b.stall_ms * rng.uniform(0.6, 1.6) if rng.random() < b.stall_prob else 0.0
        elapsed = copy_s + sync_ms / 1000
        nxt = hot * (1 - math.exp(-dirty * elapsed / hot))
        if rounds == 1 or nxt / bw * 1000 > w.downtime_limit_ms:
            phases["page_copy"] += copy_s * 1000
            phases["dirty_sync"] += sync_ms
            phases["mmu_lock_stall"] += stall_ms
        if nxt / bw * 1000 <= w.downtime_limit_ms or rounds >= 30 or (
                rounds > 3 and nxt >= pending * 0.97):
            final_copy = nxt / bw * 1000
            dev = b.device_state_ms * rng.uniform(0.9, 1.3)
            downtime = final_copy + sync_ms + dev + stall_ms
            converged = nxt / bw * 1000 <= w.downtime_limit_ms
            return {"downtime_ms": downtime, "total_ms": sum(phases.values()) + downtime,
                    "rounds": rounds, "converged": converged,
                    "down_phases": {"page_copy": final_copy, "dirty_sync": sync_ms,
                                    "device_state": dev, "mmu_lock_stall": stall_ms}}
        pending = nxt


def pct(xs: list[float], p: float) -> float:
    s = sorted(xs)
    k = max(0, min(len(s) - 1, math.ceil(p / 100 * len(s)) - 1))
    return s[k]


def share(runs: list[dict]) -> dict:
    tot = {p: sum(r["down_phases"][p] for r in runs) for p in PHASES}
    all_ = sum(tot.values()) or 1.0
    return {p: round(100 * v / all_, 1) for p, v in tot.items()}


def measure(w: Workload, b: Build, n: int = 400, seed: int = 7) -> dict:
    rng = random.Random(f"{seed}:{w.id}:{b.id}")
    runs = [migrate_once(w, b, rng) for _ in range(n)]
    runs_sorted = sorted(runs, key=lambda r: r["downtime_ms"])
    tail = runs_sorted[-max(1, n // 100):]
    body = runs_sorted[: n // 2]
    d = [r["downtime_ms"] for r in runs]
    tail_share, body_share = share(tail), share(body)
    lift = {p: round(tail_share[p] - body_share[p], 1) for p in PHASES}
    top = max(PHASES, key=lambda p: lift[p])
    return {
        "workload": w.id, "build": b.id, "runs": n,
        "downtime_ms": {"p50": round(pct(d, 50), 1), "p99": round(pct(d, 99), 1),
                        "p999": round(pct(d, 99.9), 1)},
        "total_s_p50": round(pct([r["total_ms"] for r in runs], 50) / 1000, 2),
        "rounds_p50": pct([r["rounds"] for r in runs], 50),
        "converged_pct": round(100 * sum(r["converged"] for r in runs) / n, 1),
        "slo_ms": w.downtime_limit_ms,
        "slo_miss_pct": round(100 * sum(x > w.downtime_limit_ms for x in d) / n, 1),
        "median_share": body_share, "tail_share": tail_share, "tail_lift": lift,
        "tail_bottleneck": {"phase": top, "path": PHASE_PATH[top],
                            "lift_points": lift[top]},
    }
