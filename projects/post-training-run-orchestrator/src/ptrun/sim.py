from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import asdict, dataclass

GPUS = 16
POOL = 8
CKPT_WRITE = 12.0
CKPT_LOAD = 15.0
DETECT = 30.0
RESTART = 45.0
MODES = ("sft", "rl", "opd")
FAULTS = ("none", "worker_crash", "nan_loss")
METRIC = {"sft": "train loss", "rl": "mean reward", "opd": "KL to teacher"}


@dataclass(frozen=True)
class Config:
    mode: str = "rl"
    steps: int = 60
    overlap: bool = False
    checkpoint_every: int = 0
    fault: str = "none"
    fault_step: int = 42
    seed: int = 7

    def check(self) -> None:
        if self.mode not in MODES or self.fault not in FAULTS:
            raise ValueError("unknown mode or fault")
        if not 10 <= self.steps <= 200:
            raise ValueError("steps must be 10..200")
        if not 0 <= self.checkpoint_every <= self.steps:
            raise ValueError("checkpoint_every must be 0..steps")
        if self.fault != "none" and not 1 <= self.fault_step < self.steps:
            raise ValueError("fault_step must fall inside the run")

    @property
    def run_id(self) -> str:
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:10]


def dataset_version(mode: str) -> str:
    name = {"sft": "instruct-mix", "rl": "math-prompts", "opd": "chat-prompts"}[mode]
    shards = "".join(f"{name}:{i}:{(i * 2654435761) % 997};" for i in range(64))
    return f"{name}@{hashlib.sha256(shards.encode()).hexdigest()[:8]}"


def step_stages(cfg: Config, step: int) -> dict[str, tuple[float, float]]:
    """stage -> (seconds on the critical path if run in order, GPU-seconds of useful work)."""
    rng = random.Random(f"{cfg.seed}:{step}")
    if cfg.mode == "sft":
        return {
            "data load": (0.6, 0.0),
            "forward/backward": (6.4, 6.4 * GPUS),
            "all-reduce": (1.2, 0.0),
            "optimizer": (0.4, 0.4 * GPUS),
        }
    lens = [rng.lognormvariate(math.log(13.0), 0.32) for _ in range(POOL)]
    rollout = (max(lens), sum(lens))
    learn = (9.0, 9.0 * POOL)
    if cfg.mode == "rl":
        return {"rollout generation": rollout, "reward computation": (3.0, 0.0), "learner update": learn}
    teacher = (10.0, 10.0 * POOL)
    return {"rollout generation": rollout, "teacher inference": teacher, "learner update": learn}


def step_wall(cfg: Config, stages: dict[str, tuple[float, float]], first: bool) -> float:
    d = {k: v[0] for k, v in stages.items()}
    serial = sum(d.values())
    if not cfg.overlap or first:
        return serial
    if cfg.mode == "sft":
        return serial - d["data load"]
    head = d["rollout generation"]
    tail = serial - head
    return max(head, tail)


def metric(cfg: Config, step: int) -> float:
    n = random.Random(f"m{cfg.seed}:{step}").gauss(0, 0.012)
    s = cfg.steps
    if cfg.mode == "sft":
        return round(2.2 * math.exp(-step / (s * 0.4)) + 0.9 + n, 4)
    if cfg.mode == "rl":
        stale = 0.97 if cfg.overlap else 1.0
        return round((0.2 + 0.55 * (1 - math.exp(-step / (s * 0.35)))) * stale + n, 4)
    return round(1.4 * math.exp(-step / (s * 0.3)) + 0.08 + n, 4)


def run(cfg: Config) -> dict:
    cfg.check()
    t = 0.0
    step = 0
    high = 0
    last_ckpt = 0
    useful = 0.0
    wasted = 0.0
    recomputed = 0
    fault_fired = False
    events: list[dict] = []
    ckpts: list[dict] = []
    totals: dict[str, float] = {}
    ratios: list[float] = []
    curve: dict[int, float] = {}
    dataset = dataset_version(cfg.mode)

    def ev(kind: str, detail: str) -> None:
        events.append({"t": round(t, 1), "kind": kind, "detail": detail})

    ev("start", f"{cfg.mode} run {cfg.run_id} on {GPUS} GPUs, dataset {dataset}")
    while step < cfg.steps:
        st = step_stages(cfg, step)
        wall = step_wall(cfg, st, first=step == 0)
        gpu_s = sum(v[1] for v in st.values())
        if cfg.fault == "worker_crash" and step == cfg.fault_step and not fault_fired:
            fault_fired = True
            t += wall / 2
            wasted += gpu_s / 2
            ev("fault", f"worker 11 lost mid-step {step}")
            t += DETECT
            ev("detect", f"heartbeat timeout after {DETECT:.0f}s")
            t += RESTART + CKPT_LOAD
            ev("recover", f"replacement worker joined, resumed from checkpoint step {last_ckpt}")
            recomputed += step - last_ckpt
            step = last_ckpt
            continue
        t += wall
        for k, (d, _) in st.items():
            totals[k] = totals.get(k, 0.0) + d
        if cfg.mode != "sft":
            ratios.append(st["rollout generation"][0] / (st["rollout generation"][1] / POOL))
        if step >= high:
            useful += gpu_s
            high = step + 1
        else:
            wasted += gpu_s
        if cfg.fault == "nan_loss" and step == cfg.fault_step and not fault_fired:
            fault_fired = True
            ev("fault", f"loss became NaN at step {step}")
            wasted += gpu_s
            useful -= gpu_s
            high = step
            t += CKPT_LOAD
            ev("recover", f"loss guard rolled back to checkpoint step {last_ckpt}, batch {step} quarantined")
            recomputed += step - last_ckpt
            step = last_ckpt
            continue
        curve[step] = metric(cfg, step)
        step += 1
        if cfg.checkpoint_every and step % cfg.checkpoint_every == 0 and step < cfg.steps:
            t += CKPT_WRITE
            last_ckpt = step
            ckpts.append({"step": step, "t": round(t, 1)})
            ev("checkpoint", f"step {step} written")
    t += CKPT_WRITE
    ckpts.append({"step": cfg.steps, "t": round(t, 1)})
    ev("checkpoint", f"final step {cfg.steps} written")
    ev("done", f"{cfg.steps} steps, {recomputed} recomputed")

    series = [curve[i] for i in range(cfg.steps)]
    wall_total = round(t, 1)
    return {
        "run_id": cfg.run_id,
        "config": asdict(cfg),
        "dataset": dataset,
        "metric_name": METRIC[cfg.mode],
        "wall_seconds": wall_total,
        "goodput_utilization": round(useful / (GPUS * t), 3),
        "wasted_gpu_seconds": round(wasted),
        "recomputed_steps": recomputed,
        "stage_seconds": {k: round(v, 1) for k, v in totals.items()},
        "series": series,
        "series_hash": hashlib.sha256(json.dumps(series).encode()).hexdigest()[:12],
        "final_metric": series[-1],
        "checkpoints": ckpts,
        "events": events,
        "straggler_ratio": round(sum(ratios) / len(ratios), 2) if ratios else None,
        "bottleneck": bottleneck(cfg, totals, ratios, wasted, useful),
    }


def bottleneck(cfg: Config, totals: dict[str, float], ratios: list[float], wasted: float, useful: float) -> str:
    top = max(totals, key=lambda k: totals[k])
    share = totals[top] / sum(totals.values())
    if wasted > 0.04 * useful:
        lost = wasted / (wasted + useful)
        return f"{lost:.0%} of GPU time was recomputation after a fault; checkpoint more often (see the sweep)."
    if ratios and top == "rollout generation" and sum(ratios) / len(ratios) > 1.4 and not cfg.overlap:
        ratio = sum(ratios) / len(ratios)
        return f"Rollout stragglers set the step time (slowest worker is {ratio:.2f}x the mean) and the other GPUs wait; overlap the stages."
    if cfg.mode == "sft" and not cfg.overlap:
        return f"{top} is {share:.0%} of the critical path; prefetch the next batch to hide data load."
    return f"{top} is {share:.0%} of the critical path."


def checkpoint_sweep(cfg: Config) -> list[dict]:
    """Mean over crashes at evenly spaced steps, so one lucky fault position cannot pick the interval."""
    points = [round(cfg.steps * f) for f in (0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 0.95)]
    out = []
    for every in (0, 5, 10, 20, 40):
        if every > cfg.steps:
            continue
        rs = [run(Config(**{**asdict(cfg), "checkpoint_every": every, "fault": "worker_crash", "fault_step": p})) for p in points]
        out.append(
            {
                "checkpoint_every": every,
                "wall_seconds": round(sum(r["wall_seconds"] for r in rs) / len(rs), 1),
                "recomputed_steps": round(sum(r["recomputed_steps"] for r in rs) / len(rs), 1),
                "goodput": round(sum(r["goodput_utilization"] for r in rs) / len(rs), 3),
            }
        )
    return out
