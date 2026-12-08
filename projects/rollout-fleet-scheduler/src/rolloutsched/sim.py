"""One-second-tick simulation of rollout generation on GPU workers.

A job is a list of rollouts (agent episodes: generate, step the environment, compute the reward). Each runs on one worker at a time. Spot workers are preempted
at seeded random times; the scheduler retries, optionally resuming from the last checkpoint, scales the pool, and may hedge stragglers."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

SPOT_RATE = 0.90
ONDEMAND_RATE = 2.80
STARTUP_S = 90
MIN_BILLED_S = 60
IDLE_TERMINATE_S = 45
SCALE_EVERY_S = 30
CKPT_WRITE_S = 3
MAX_ATTEMPTS = 4
HEDGE_AFTER_S = 240

WORKLOADS = {
    "rl-longtail": {"label": "RL rollouts, long tail", "n": 240, "text": "240 agent episodes; most take 40-140 s, about 1 in 15 runs 500-900 s."},
    "opd-uniform": {"label": "Distillation rollouts, uniform", "n": 160, "text": "160 teacher-scored generations of similar length (90-150 s)."},
}
PREEMPTION = {"calm": 1.0, "storm": 6.0}


@dataclass(frozen=True)
class Policy:
    id: str
    label: str
    spot: bool = True
    min_workers: int = 8
    max_workers: int = 8
    ckpt_s: int = 0
    hedge: bool = False

    @property
    def autoscale(self) -> bool:
        return self.max_workers > self.min_workers


POLICIES = [
    Policy("fixed-spot", "Fixed 8 spot, restart on failure", True, 8, 8),
    Policy("fixed-ondemand", "Fixed 8 on-demand", False, 8, 8),
    Policy("auto-spot", "Autoscale 2-16 spot, restart on failure", True, 2, 16),
    Policy("auto-spot-ckpt", "Autoscale 2-16 spot, checkpoint every 60 s", True, 2, 16, 60),
    Policy("auto-spot-ckpt-hedge", "Autoscale 2-24 spot, checkpoint, hedge stragglers", True, 2, 24, 60, True),
    Policy("auto-ondemand", "Autoscale 2-16 on-demand", False, 2, 16),
]
BY_ID = {p.id: p for p in POLICIES}


def durations(workload: str, seed: int) -> list[int]:
    rng = random.Random(f"{workload}:{seed}")
    n = WORKLOADS[workload]["n"]
    if workload == "opd-uniform":
        return [rng.randint(90, 150) for _ in range(n)]
    return [rng.randint(500, 900) if rng.random() < 1 / 15 else rng.randint(40, 140) for _ in range(n)]


@dataclass
class _Worker:
    wid: int
    spawned: int
    ready: int
    preempt: float
    task: int | None = None
    ended: int | None = None
    idle_since: int = 0


@dataclass
class _Task:
    tid: int
    total: int
    progress: float = 0.0
    ckpt: float = 0.0
    attempts: int = 0
    state: str = "pending"
    runners: list[int] = field(default_factory=list)


def _preempt_at(seed: int, wid: int, start: int, per_hour: float) -> float:
    if per_hour <= 0:
        return math.inf
    return start + random.Random(f"preempt:{seed}:{wid}").expovariate(per_hour / 3600)


def simulate(policy: Policy, workload: str = "rl-longtail", pressure: str = "calm", seed: int = 7, horizon: int = 14400) -> dict:
    total_by_task = durations(workload, seed)
    tasks = [_Task(i, d) for i, d in enumerate(total_by_task)]
    pending = list(range(len(tasks)))
    rate = PREEMPTION[pressure] if policy.spot else 0.0
    workers: list[_Worker] = []
    next_wid = 0
    lost_s = 0.0
    hedge_cancel_s = 0.0
    preemptions = retries = 0
    speed = policy.ckpt_s / (policy.ckpt_s + CKPT_WRITE_S) if policy.ckpt_s else 1.0
    timeline: list[dict] = []
    t = 0

    def spawn(now: int) -> None:
        nonlocal next_wid
        workers.append(_Worker(next_wid, now, now + STARTUP_S, _preempt_at(seed, next_wid, now, rate), idle_since=now + STARTUP_S))
        next_wid += 1

    def live() -> list[_Worker]:
        return [w for w in workers if w.ended is None]

    for _ in range(policy.min_workers):
        spawn(0)

    def release(task: _Task, w: _Worker) -> None:
        w.task = None
        task.runners.remove(w.wid)

    while t < horizon:
        if all(x.state in ("done", "failed") for x in tasks):
            break
        for w in live():
            if w.preempt <= t:
                w.ended = t
                preemptions += 1
                if w.task is not None:
                    task = tasks[w.task]
                    release(task, w)
                    if not task.runners and task.state == "running":
                        kept = task.ckpt if policy.ckpt_s else 0.0
                        lost_s += task.progress - kept
                        task.progress = kept
                        if task.attempts >= MAX_ATTEMPTS:
                            task.state = "failed"
                        else:
                            task.state = "pending"
                            pending.insert(0, task.tid)
                            retries += 1
        if policy.autoscale and t % SCALE_EVERY_S == 0:
            lw = live()
            busy = sum(1 for w in lw if w.task is not None)
            want = min(policy.max_workers, max(policy.min_workers, busy + len(pending)))
            if want > len(lw):
                for _ in range(want - len(lw)):
                    spawn(t)
        elif not policy.autoscale:
            for _ in range(policy.min_workers - len(live())):
                spawn(t)
        if policy.autoscale and not pending:
            for w in live():
                if w.task is None and w.ready <= t and t - w.idle_since >= IDLE_TERMINATE_S and len(live()) > policy.min_workers:
                    w.ended = t
        if policy.autoscale and pending:
            lw = live()
            if len(lw) < policy.min_workers:
                for _ in range(policy.min_workers - len(lw)):
                    spawn(t)
        for w in live():
            if w.task is None and w.ready <= t and pending:
                task = tasks[pending.pop(0)]
                task.attempts += 1
                task.state = "running"
                task.runners.append(w.wid)
                w.task = task.tid
        if policy.hedge and not pending:
            idle = [w for w in live() if w.task is None and w.ready <= t]
            for task in tasks:
                if not idle:
                    break
                if task.state == "running" and len(task.runners) == 1 and task.progress >= HEDGE_AFTER_S:
                    w = idle.pop()
                    task.runners.append(w.wid)
                    w.task = task.tid
        for w in live():
            if w.task is None or w.ready > t:
                continue
            task = tasks[w.task]
            if task.state != "running":
                continue
            if w.wid != task.runners[0] and len(task.runners) > 1:
                continue
            task.progress += speed
            if policy.ckpt_s:
                task.ckpt = math.floor(task.progress / policy.ckpt_s) * policy.ckpt_s * 1.0
            if task.progress >= task.total:
                task.state = "done"
                for rid in list(task.runners):
                    rw = workers[rid]
                    if rid != w.wid:
                        hedge_cancel_s += task.progress
                    release(task, rw)
                    rw.idle_since = t + 1
        if t % 30 == 0:
            lw = live()
            timeline.append({"t": t, "workers": len(lw), "busy": sum(1 for w in lw if w.task is not None and w.ready <= t), "pending": len(pending), "done": sum(1 for x in tasks if x.state == "done")})
        t += 1

    for w in workers:
        if w.ended is None:
            w.ended = t
    billed = sum(max(MIN_BILLED_S, (w.ended or t) - w.spawned) for w in workers)
    rate_hr = SPOT_RATE if policy.spot else ONDEMAND_RATE
    done = [x for x in tasks if x.state == "done"]
    failed = [x for x in tasks if x.state == "failed"]
    useful = sum(x.total for x in done)
    timeline.append({"t": t, "workers": 0, "busy": 0, "pending": 0, "done": len(done)})
    return {
        "policy": policy.id, "label": policy.label, "workload": workload, "pressure": pressure, "seed": seed,
        "rollouts": len(tasks), "done": len(done), "failed": len(failed),
        "makespan_s": t, "preemptions": preemptions, "retries": retries,
        "peak_workers": max(m["workers"] for m in timeline),
        "billed_gpu_s": billed, "useful_gpu_s": useful,
        "utilisation_pct": round(100 * useful / billed, 1) if billed else 0.0,
        "lost_gpu_s": round(lost_s + hedge_cancel_s), "cost_usd": round(billed * rate_hr / 3600, 2),
        "cost_per_rollout_usd": round(billed * rate_hr / 3600 / len(done), 4) if done else None,
        "timeline": timeline,
    }
