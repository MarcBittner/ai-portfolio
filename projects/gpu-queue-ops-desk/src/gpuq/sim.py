"""Discrete-event simulation of one week on a GPU cluster. Deterministic: same options, same numbers."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field, replace

GPUS_PER_NODE = 8
HORIZON = 168.0
RATE = 2.5  # assumed $ per GPU-hour
TEAMS = ("research", "inference", "platform")


@dataclass(frozen=True)
class Job:
    id: str
    team: str
    gpus: int
    hours: float
    submit: float
    priority: int = 1


@dataclass(frozen=True)
class Options:
    nodes: int = 12
    backfill: bool = False
    fair_share: bool = False
    pack: bool = False
    repair_hours: float = 18.0
    checkpoint_hours: float = 6.0


@dataclass
class Run:
    job: Job
    left: float
    queued_at: float
    first_start: float | None = None
    start: float = 0.0
    alloc: dict[int, int] = field(default_factory=dict)
    gpu_hours: float = 0.0
    done: float | None = None
    restarts: int = 0


FAILURES = ((14.0, 2), (31.0, 7), (52.0, 0), (77.0, 9), (101.0, 4), (126.0, 11), (149.0, 5))


def workload(seed: int = 7) -> list[Job]:
    rng = random.Random(seed)
    jobs, t = [], 0.0
    shapes = ((1, 0.30), (2, 0.20), (4, 0.18), (8, 0.18), (16, 0.09), (32, 0.05))
    while t < HORIZON - 12:
        gpus = rng.choices([s for s, _ in shapes], [w for _, w in shapes])[0]
        team = rng.choices(TEAMS, (0.6, 0.25, 0.15))[0]
        hours = round(rng.uniform(1, 6) if gpus < 8 else rng.uniform(4, 20), 1)
        jobs.append(Job(f"job-{len(jobs) + 1:03d}", team, gpus, hours, round(t, 2),
                        2 if team == "inference" else 1))
        t += rng.expovariate(1 / 0.62)
    return jobs


def place(free: dict[int, int], gpus: int, pack: bool) -> dict[int, int] | None:
    """Jobs above one node need whole empty nodes (gang placement on one fabric)."""
    if gpus > GPUS_PER_NODE:
        need = math.ceil(gpus / GPUS_PER_NODE)
        empty = sorted(n for n, f in free.items() if f == GPUS_PER_NODE)
        return {n: GPUS_PER_NODE for n in empty[:need]} if len(empty) >= need else None
    fits = [(f, n) for n, f in free.items() if f >= gpus]
    if not fits:
        return None
    _, node = min(fits) if pack else max(fits, key=lambda x: (x[0], -x[1]))
    return {node: gpus}


def _shadow(free: dict[int, int], running: list[Run], head: Job, now: float, pack: bool) -> float:
    pool = dict(free)
    for r in sorted(running, key=lambda r: r.start + r.left):
        for n, g in r.alloc.items():
            if n in pool:
                pool[n] += g
        if place(pool, head.gpus, pack):
            return max(now, r.start + r.left)
    return math.inf


def simulate(opts: Options, jobs: list[Job] | None = None, failures=FAILURES) -> dict:
    jobs = workload() if jobs is None else jobs
    free = {n: GPUS_PER_NODE for n in range(opts.nodes)}
    pending = sorted(jobs, key=lambda j: j.submit)
    events = sorted((t, n) for t, n in failures if n < opts.nodes)
    repairs: list[tuple[float, int]] = []
    queue: list[Run] = []
    running: list[Run] = []
    finished: list[Run] = []
    used = {t: 0.0 for t in TEAMS}
    depth: list[int] = []
    now, useful, lost, i = 0.0, 0.0, 0.0, 0

    def release(r: Run) -> None:
        for n, g in r.alloc.items():
            if n in free:
                free[n] += g
        running.remove(r)

    def start(r: Run, alloc: dict[int, int]) -> None:
        for n, g in alloc.items():
            free[n] -= g
        r.alloc, r.start = alloc, now
        r.first_start = now if r.first_start is None else r.first_start
        queue.remove(r)
        running.append(r)

    while now < HORIZON:
        while i < len(pending) and pending[i].submit <= now:
            queue.append(Run(pending[i], pending[i].hours, pending[i].submit))
            i += 1

        def order(r: Run):
            share = used[r.job.team] if opts.fair_share else 0.0
            return (-r.job.priority if opts.fair_share else 0, share, r.queued_at, r.job.id)

        blocked = None
        for r in sorted(queue, key=order):
            alloc = place(free, r.job.gpus, opts.pack)
            if blocked is None:
                if alloc:
                    start(r, alloc)
                    used[r.job.team] += r.job.gpus * r.left
                    continue
                if not opts.backfill:
                    break
                blocked = (r, _shadow(free, running, r.job, now, opts.pack))
            elif alloc and now + r.left <= blocked[1]:
                start(r, alloc)
                used[r.job.team] += r.job.gpus * r.left

        nexts = [HORIZON, math.floor(now) + 1.0]
        if i < len(pending):
            nexts.append(pending[i].submit)
        nexts += [r.start + r.left for r in running]
        if events:
            nexts.append(events[0][0])
        nexts += [t for t, _ in repairs]
        nxt = max(now, min(nexts))
        if math.floor(nxt) > math.floor(now):
            depth.append(len(queue))
        now = nxt

        for r in [r for r in running if r.start + r.left <= now + 1e-9]:
            release(r)
            r.gpu_hours += r.job.gpus * r.left
            useful += r.job.gpus * r.job.hours
            r.done, r.left = now, 0.0
            finished.append(r)
        while events and events[0][0] <= now:
            _, node = events.pop(0)
            if node not in free:
                continue
            for r in [r for r in running if node in r.alloc]:
                ran = now - r.start
                kept = math.floor(ran / opts.checkpoint_hours) * opts.checkpoint_hours
                release(r)
                r.gpu_hours += r.job.gpus * ran
                lost += r.job.gpus * (ran - kept)
                r.left -= kept
                r.restarts += 1
                r.queued_at = r.job.submit
                queue.append(r)
            del free[node]
            repairs.append((now + opts.repair_hours, node))
        for t, node in [x for x in repairs if x[0] <= now]:
            repairs.remove((t, node))
            free[node] = GPUS_PER_NODE

    for r in running:
        ran = HORIZON - r.start
        r.gpu_hours += r.job.gpus * ran
        useful += r.job.gpus * (r.job.hours - r.left + ran)

    everyone = finished + running + queue
    waits = sorted((r.first_start if r.first_start is not None else HORIZON) - r.job.submit for r in everyone)
    capacity = opts.nodes * GPUS_PER_NODE * HORIZON
    spend = capacity * RATE
    return {
        "utilisation": round(100 * useful / capacity, 1),
        "useful_gpu_hours": round(useful),
        "lost_gpu_hours": round(lost),
        "median_wait": round(waits[len(waits) // 2], 1) if waits else 0.0,
        "p95_wait": round(waits[int(len(waits) * 0.95)], 1) if waits else 0.0,
        "max_queue": max(depth, default=0),
        "finished": len(finished),
        "submitted": len(everyone),
        "restarts": sum(r.restarts for r in everyone),
        "cost_per_useful_gpu_hour": round(spend / useful, 2) if useful else 0.0,
        "depth": depth,
        "jobs": {r.job.id: {"team": r.job.team, "gpus": r.job.gpus, "hours": r.job.hours,
                            "wait": None if r.first_start is None else round(r.first_start - r.job.submit, 1),
                            "cost": round(r.gpu_hours * RATE), "restarts": r.restarts,
                            "state": "done" if r.done is not None else ("running" if r in running else "queued")}
                 for r in everyone},
    }


POLICIES = {
    "fifo": ("FIFO, spread placement (today)", Options()),
    "backfill": ("Backfill and packing", Options(backfill=True, pack=True)),
    "fair": ("Backfill, packing and fair share", Options(backfill=True, pack=True, fair_share=True)),
}

# engineer-weeks are stated assumptions, not measurements
PROJECTS = (
    ("backfill", "Backfill scheduler", 3, {"backfill": True}),
    ("pack", "Topology-aware packing", 2, {"pack": True}),
    ("validate", "Automated node validation and return", 5, {"repair_hours": 4.0}),
    ("checkpoint", "Hourly checkpointing", 4, {"checkpoint_hours": 1.0}),
    ("fair", "Fair share across teams", 2, {"fair_share": True}),
)
SEEDS = (7, 11, 23, 31, 47)


def _mean(opts: Options) -> dict:
    runs = [simulate(opts, workload(s)) for s in SEEDS]
    keys = ("utilisation", "useful_gpu_hours", "lost_gpu_hours", "median_wait", "p95_wait")
    return {k: round(sum(r[k] for r in runs) / len(runs), 1) for k in keys}


def roadmap() -> dict:
    """Each project alone against today, averaged over five synthetic weeks so one lucky week cannot rank it."""
    base = _mean(Options())
    rows = []
    for key, name, weeks, change in PROJECTS:
        m = _mean(replace(Options(), **change))
        gain = round((m["useful_gpu_hours"] - base["useful_gpu_hours"]) * RATE)
        rows.append({"key": key, "name": name, "eng_weeks": weeks, "dollars_per_week": gain,
                     "per_eng_week": round(gain / weeks), "p95_wait": m["p95_wait"],
                     "median_wait": m["median_wait"], "utilisation": m["utilisation"]})
    rows.sort(key=lambda r: -r["per_eng_week"])
    return {"baseline": base, "projects": rows}
