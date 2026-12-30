from __future__ import annotations

import hashlib
import heapq
from collections import deque
from typing import Literal

from pydantic import BaseModel, Field, model_validator

PLACES = {
    "workstations": {"name": "GPU workstations", "slots": 4, "mem_max": 64, "rate": 0.0, "start_min": 0.2,
                     "interrupt": 0.0, "controlled_ok": True},
    "cluster": {"name": "On-prem Slurm cluster", "slots": 48, "mem_max": 64, "rate": 0.9, "start_min": 1.0,
                "interrupt": 0.02, "controlled_ok": True},
    "cloud": {"name": "Cloud Kubernetes (commercial region)", "slots": 400, "mem_max": 32, "rate": 1.6,
              "start_min": 3.0, "interrupt": 0.08, "controlled_ok": False},
}
MAX_VARIANTS = 1200
BAD_GEOMETRY_EXIT = 42


class Study(BaseModel):
    place: Literal["workstations", "cluster", "cloud"] = "cluster"
    data: Literal["open", "controlled"] = "open"
    cell_min: float = Field(5, ge=3, le=30)
    cell_max: float = Field(14, ge=3, le=30)
    cell_steps: int = Field(12, ge=1, le=60)
    wall_min: float = Field(0.4, ge=0.2, le=6)
    wall_max: float = Field(2.4, ge=0.2, le=6)
    wall_steps: int = Field(10, ge=1, le=60)
    minutes_at_8mm: float = Field(6, gt=0, le=240)
    workers: int = Field(24, ge=1, le=400)
    seats: int = Field(32, ge=1, le=400)
    memory_gb: int = Field(8, ge=2, le=64)
    retries: int = Field(2, ge=0, le=5)
    timeout_min: float = Field(30, gt=0, le=1440)
    pressure_max_kpa: float = Field(40, gt=0, le=10000)

    @model_validator(mode="after")
    def ranges(self) -> Study:
        if self.cell_min > self.cell_max:
            raise ValueError("cell_min is larger than cell_max")
        if self.wall_min > self.wall_max:
            raise ValueError("wall_min is larger than wall_max")
        if self.cell_steps * self.wall_steps > MAX_VARIANTS:
            raise ValueError(f"the study has more than {MAX_VARIANTS} variants")
        return self


def spread(low: float, high: float, steps: int) -> list[float]:
    if steps == 1:
        return [round(low, 3)]
    return [round(low + (high - low) * i / (steps - 1), 3) for i in range(steps)]


def chance(*parts: object) -> float:
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def variants(study: Study) -> list[dict]:
    out = []
    for cell in spread(study.cell_min, study.cell_max, study.cell_steps):
        for wall in spread(study.wall_min, study.wall_max, study.wall_steps):
            out.append({"id": len(out), "cell_mm": cell, "wall_mm": wall,
                        "need_gb": round(2 + 220 / cell**2, 1),
                        "minutes": round(study.minutes_at_8mm * (8 / cell) ** 1.5, 2)})
    return out


def evaluate(cell: float, wall: float) -> dict | None:
    """Stand-in for the notebook: invented formulas. None means no valid solid."""
    ratio = wall / cell
    if ratio > 0.25:
        return None
    density = 3 * ratio
    return {"mass_kg": round(4 * density + 0.4, 2),
            "heat_kw": round(60 * ratio**0.5 * (8 / cell) ** 0.7, 2),
            "pressure_kpa": round(6 * (8 / cell) / (1 - density) ** 2, 1)}


def cache_key(study: Study, v: dict) -> str:
    return f"{study.data}:{v['cell_mm']}:{v['wall_mm']}:{study.minutes_at_8mm}"


def schedule(study: Study, todo: list[dict]) -> dict:
    place = PLACES[study.place]
    slots = min(study.workers, study.seats, place["slots"])
    queue = deque((v, 1, min(study.memory_gb, place["mem_max"])) for v in todo)
    free = list(range(slots))
    running: list[tuple] = []
    warm: set[int] = set()
    now = busy = 0.0
    done: dict[int, dict] = {}
    failed: dict[int, str] = {}
    events: list[dict] = []
    spans: list[tuple[float, float]] = []
    attempts = peak = retried = order = 0

    def note(v: dict, attempt: int, what: str, then: str) -> None:
        events.append({"minute": round(now, 1), "variant": v["id"], "attempt": attempt, "what": what, "then": then})

    while queue or running:
        while queue and free:
            v, attempt, mem = queue.popleft()
            slot = free.pop()
            start = 0.0 if slot in warm else place["start_min"]
            warm.add(slot)
            if evaluate(v["cell_mm"], v["wall_mm"]) is None:
                outcome, work = "geometry", v["minutes"] * 0.15
            elif v["need_gb"] > mem:
                outcome, work = "memory", v["minutes"] * 0.3
            elif chance("interrupt", study.place, v["cell_mm"], v["wall_mm"], attempt) < place["interrupt"]:
                outcome, work = "interrupted", v["minutes"] * chance("when", v["cell_mm"], v["wall_mm"], attempt)
            else:
                outcome, work = "ok", v["minutes"]
            if outcome != "geometry" and work > study.timeout_min:
                outcome, work = "timeout", study.timeout_min
            order += 1
            attempts += 1
            heapq.heappush(running, (now + start + work, order, slot, v, attempt, mem, outcome))
            spans.append((now, now + start + work))
            busy += start + work
        peak = max(peak, len(running))
        now, _, slot, v, attempt, mem, outcome = heapq.heappop(running)
        free.append(slot)
        if outcome == "ok":
            done[v["id"]] = v
        elif outcome == "geometry":
            failed[v["id"]] = "geometry"
            note(v, attempt, "no valid solid", "not retried: the same inputs fail the same way")
        elif outcome == "timeout":
            failed[v["id"]] = "timeout"
            note(v, attempt, "time limit reached", "not retried: raise the limit")
        else:
            next_mem = min(mem * 2, place["mem_max"]) if outcome == "memory" else mem
            label = "out of memory" if outcome == "memory" else "node interrupted"
            if attempt <= study.retries and (outcome != "memory" or next_mem > mem):
                retried += 1
                queue.append((v, attempt + 1, next_mem))
                note(v, attempt, label, f"retry with {next_mem} GB")
            else:
                failed[v["id"]] = outcome
                note(v, attempt, label, "gave up")

    width = now / 40 if now else 0
    load = [sum(1 for a, b in spans if a < (i + 0.5) * width < b) for i in range(40)] if width else []
    return {"slots": slots, "minutes": round(now, 1), "busy_hours": round(busy / 60, 1),
            "cost_usd": round(busy / 60 * place["rate"], 2), "attempts": attempts, "retried": retried,
            "peak": peak, "load": load, "done": done, "failed": failed, "events": events}


def blocked(study: Study, place: str) -> str | None:
    if study.data == "controlled" and not PLACES[place]["controlled_ok"]:
        return "Export-controlled study: it may not leave the customer's own machines, so the commercial cloud is refused."
    return None


ADVICE = {
    "geometry": "walls too thick for the cell; narrow the ranges",
    "memory": "needs more memory than the retries reach; raise memory per job or add retries",
    "timeout": "slower than the time limit; raise it",
    "interrupted": "interrupted on every attempt; add retries and run again",
}


def run(study: Study, previous: tuple[Study, ...] | list[Study] = ()) -> dict:
    refusal = blocked(study, study.place)
    if refusal:
        return {"blocked": refusal}
    all_variants = variants(study)
    cached: set[str] = set()
    for earlier in previous:
        if blocked(earlier, earlier.place):
            continue
        before = [v for v in variants(earlier) if cache_key(earlier, v) not in cached]
        ok = schedule(earlier, before)["done"]
        cached |= {cache_key(earlier, v) for v in before if v["id"] in ok}
    todo = [v for v in all_variants if cache_key(study, v) not in cached]
    result = schedule(study, todo)
    done = result.pop("done")
    failed = result.pop("failed")
    rows = []
    for v in all_variants:
        reused = cache_key(study, v) in cached
        status = "reused" if reused else "ok" if v["id"] in done else failed[v["id"]]
        metrics = evaluate(v["cell_mm"], v["wall_mm"]) if status in ("ok", "reused") else None
        rows.append({"variant": v["id"], "cell_mm": v["cell_mm"], "wall_mm": v["wall_mm"], "status": status,
                     **(metrics or {"mass_kg": None, "heat_kw": None, "pressure_kpa": None})})
    feasible = [r for r in rows if r["heat_kw"] is not None and r["pressure_kpa"] <= study.pressure_max_kpa]
    reasons = sorted(set(failed.values()))
    return {
        "blocked": None,
        "variants": len(rows),
        "ran": len(todo),
        "reused": len(rows) - len(todo),
        "succeeded": sum(r["status"] in ("ok", "reused") for r in rows),
        "failed": [{"reason": k, "count": sum(x == k for x in failed.values()), "advice": ADVICE[k]} for k in reasons],
        "best": max(feasible, key=lambda r: (r["heat_kw"], -r["mass_kg"]), default=None),
        "feasible": len(feasible),
        "rows": rows,
        **result,
        "events": result["events"][:60],
        "event_count": len(result["events"]),
    }


def compare(study: Study) -> list[dict]:
    out = []
    for key, place in PLACES.items():
        other = study.model_copy(update={"place": key})
        refusal = blocked(other, key)
        if refusal:
            out.append({"place": place["name"], "blocked": refusal})
            continue
        r = schedule(other, variants(other))
        out.append({"place": place["name"], "blocked": None, "slots": r["slots"], "minutes": r["minutes"],
                    "cost_usd": r["cost_usd"], "succeeded": len(r["done"]), "failed": len(r["failed"])})
    return out


def job_file(study: Study) -> dict:
    refusal = blocked(study, study.place)
    if refusal:
        return {"name": "no file", "text": f"# {refusal}"}
    total = study.cell_steps * study.wall_steps
    parallel = min(study.workers, study.seats, PLACES[study.place]["slots"], total)
    seconds = int(study.timeout_min * 60)
    command = "headless-run study.notebook --variant-index"
    if study.place == "cloud":
        return {"name": "sweep-job.yaml", "text": f"""apiVersion: batch/v1
kind: Job
metadata:
  name: design-sweep
spec:
  completionMode: Indexed
  completions: {total}
  parallelism: {parallel}
  backoffLimitPerIndex: {study.retries}
  podFailurePolicy:
    rules:
      - action: Ignore
        onPodConditions:
          - type: DisruptionTarget
      - action: FailIndex
        onExitCodes:
          containerName: solver
          operator: In
          values: [{BAD_GEOMETRY_EXIT}]
  template:
    spec:
      restartPolicy: Never
      activeDeadlineSeconds: {seconds}
      containers:
        - name: solver
          image: registry.example.internal/headless-solver:1.0
          command: ["sh", "-c", "{command} $JOB_COMPLETION_INDEX"]
          resources:
            requests: {{cpu: "4", memory: {study.memory_gb}Gi}}
            limits: {{memory: {study.memory_gb}Gi}}
"""}
    if study.place == "cluster":
        minutes = max(1, -(-seconds // 60))
        return {"name": "sweep.sbatch", "text": f"""#!/bin/bash
#SBATCH --job-name=design-sweep
#SBATCH --array=0-{total - 1}%{parallel}
#SBATCH --cpus-per-task=4
#SBATCH --mem={study.memory_gb}G
#SBATCH --time={minutes}
#SBATCH --requeue
#SBATCH --output=logs/%A_%a.log

apptainer exec headless-solver.sif {command} "$SLURM_ARRAY_TASK_ID"
"""}
    return {"name": "sweep.sh", "text": f"""#!/bin/sh
# Run on each workstation; {parallel} jobs at once.
seq 0 {total - 1} | xargs -P {parallel} -I {{}} \\
  timeout {seconds} docker run --rm --gpus all --network none --memory {study.memory_gb}g \\
  registry.example.internal/headless-solver:1.0 {command} {{}}
"""}
