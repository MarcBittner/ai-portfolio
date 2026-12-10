"""Batch inference on a pool of GPU workers, on a virtual clock.

Predictions are computed for real from the pixels. GPU time, storage latency and faults are
simulated, so a run is deterministic and a two-hour job replays in a second.
"""

from __future__ import annotations

import heapq
import random
from collections import deque
from dataclasses import asdict, dataclass
from functools import lru_cache

from . import dataset
from .models import REGISTRY, Model, content_hash
from .store import ResultStore

GPU_GB = 16.0
GPU_PER_HOUR = 0.80
LOAD_MS_PER_IMAGE = 28.0
LEASE_TIMEOUT_S = 12.0
SHARD = 32
MAX_ATTEMPTS = 3
# Each simulated frame stands for this many real ones, so the cost figures are readable.
SCALE = 25


@dataclass
class Config:
    model: str = "detector-large"
    workers: int = 4
    batch_size: int = 16
    prefetch: int = 8
    faults: bool = True
    checkpoint: bool = True
    frames: int = dataset.SIZE
    seed: int = 7


@dataclass
class Task:
    shard: int
    pending: list[int]
    attempts: int = 0


@lru_cache(maxsize=4096)
def _predict(key: str, name: str, i: int) -> dict:
    return REGISTRY[name].predict(dataset.decode(i))


def batch_gb(model: Model, batch: int) -> float:
    return model.spec.weights_gb + model.spec.gb_per_image * batch


def run(cfg: Config, store: ResultStore | None = None, predict: bool = True) -> dict:
    model = REGISTRY[cfg.model]
    spec = model.spec
    store = store if store is not None else ResultStore()
    dups_before = store.duplicate_writes
    rng = random.Random(cfg.seed)
    ids = list(range(cfg.frames))
    skipped = 0
    todo = []
    for i in ids:
        s = dataset.sample(i)
        if s.pixels is not None and store.key(i, spec.key, content_hash(s)) in store.docs:
            skipped += 1
        else:
            todo.append(i)
    queue = deque(Task(n, todo[a : a + SHARD]) for n, a in enumerate(range(0, len(todo), SHARD)))
    shards = len(queue)
    t = {"gpu": 0.0, "wait": 0.0, "load_model": 0.0, "wasted": 0.0}
    counts = {"batches": 0, "oom_splits": 0, "preemptions": 0, "storage_retries": 0, "computed": 0}
    events: list[dict] = []
    spans: list[dict] = []
    dead: dict[int, str] = {}
    bad_tries: dict[int, int] = {}
    batch_cap = cfg.batch_size
    preempt_shards = {1, max(2, shards // 2)} if cfg.faults else set()
    preempted: set[int] = set()
    clock = [(0.0, w) for w in range(cfg.workers)]
    heapq.heapify(clock)
    warm: set[int] = set()
    ends = [0.0] * cfg.workers

    def log(at: float, worker: int, kind: str, text: str) -> None:
        events.append({"t": round(at, 1), "worker": worker, "kind": kind, "text": text})

    while queue:
        now, w = heapq.heappop(clock)
        task = queue.popleft()
        start = now
        if w not in warm:
            now += spec.load_s
            t["load_model"] += spec.load_s
            warm.add(w)
        done_this_lease: list[tuple[str, dict]] = []
        spent_this_lease = 0.0
        lost = False
        pending = list(task.pending)
        reclaim_at = len(pending) * 3 // 4
        processed = 0
        while pending:
            n = min(batch_cap, len(pending))
            if batch_gb(model, n) > GPU_GB:
                counts["oom_splits"] += 1
                new_cap = max(1, n // 2)
                log(now, w, "oom", f"batch of {n} needs {batch_gb(model, n):.1f} GB of {GPU_GB:.0f}; retrying at {new_cap}")
                now += 1.5
                t["wasted"] += 1.5
                batch_cap = new_cap
                continue
            batch, rest = pending[:n], pending[n:]
            load = n * LOAD_MS_PER_IMAGE / 1000 / max(1, cfg.prefetch)
            gpu = (spec.batch_overhead_ms + spec.ms_per_image * n) / 1000
            load, gpu = load * SCALE, gpu * SCALE
            if cfg.faults and rng.random() < 0.04:
                counts["storage_retries"] += 1
                log(now, w, "retry", f"object storage timeout on shard {task.shard}; retried with backoff")
                now += 2.0
                t["wait"] += 2.0
            # With prefetch the loader overlaps the GPU; without it the GPU sits idle while reading.
            stall = max(0.0, load - gpu) if cfg.prefetch > 1 else load
            now += stall + gpu
            t["wait"] += stall
            t["gpu"] += gpu
            spent_this_lease += stall + gpu
            counts["batches"] += 1
            results = []
            for i in batch:
                try:
                    frame = dataset.decode(i)
                except dataset.DecodeError as exc:
                    bad_tries[i] = bad_tries.get(i, 0) + 1
                    if bad_tries[i] < MAX_ATTEMPTS:
                        rest.append(i)
                    else:
                        dead[i] = str(exc)
                        log(now, w, "dead", f"{exc}; dead-lettered after {MAX_ATTEMPTS} tries")
                    continue
                key = store.key(i, spec.key, content_hash(frame))
                out = _predict(spec.key, spec.name, i) if predict else {}
                counts["computed"] += 1
                doc = {
                    "sample_id": i,
                    "model": spec.key,
                    "camera": frame.camera,
                    "condition": frame.condition,
                    "labels": sorted({d["label"] for d in out.get("detections", [])}),
                    **out,
                }
                results.append((key, doc))
            if cfg.checkpoint:
                for key, doc in results:
                    store.upsert(key, doc)
            else:
                done_this_lease.extend(results)
            pending = rest
            processed += len(results)
            if task.shard in preempt_shards and task.shard not in preempted and processed >= reclaim_at:
                preempted.add(task.shard)
                counts["preemptions"] += 1
                lost = True
                # Acknowledgement is lost with the node: the last batch is delivered twice.
                redo = pending if not cfg.checkpoint else batch + pending
                if not cfg.checkpoint:
                    t["wasted"] += spent_this_lease
                    redo = list(task.pending)
                    done_this_lease = []
                log(now, w, "preempt", f"spot GPU reclaimed on shard {task.shard}; lease expires, {len(redo)} frames requeued")
                queue.appendleft(Task(task.shard, redo, task.attempts + 1))
                break
        spans.append({"worker": w, "shard": task.shard, "start": round(start, 1), "end": round(now, 1), "lost": lost})
        ends[w] = now
        if lost:
            warm.discard(w)
            heapq.heappush(clock, (now + LEASE_TIMEOUT_S, w))
        else:
            for key, doc in done_this_lease:
                store.upsert(key, doc)
            heapq.heappush(clock, (now, w))

    makespan = max(ends) if spans else 0.0
    billed = makespan * cfg.workers
    cost = billed / 3600 * GPU_PER_HOUR
    processed_ok = cfg.frames - skipped - len(dead)
    report = {
        "frames": cfg.frames,
        "stands_for_frames": cfg.frames * SCALE,
        "processed": processed_ok,
        "skipped_already_done": skipped,
        "dead_letters": [{"sample_id": i, "reason": r} for i, r in sorted(dead.items())],
        "makespan_s": round(makespan, 1),
        "gpu_billed_s": round(billed, 1),
        "gpu_busy_s": round(t["gpu"], 1),
        "gpu_waiting_on_data_s": round(t["wait"], 1),
        "model_load_s": round(t["load_model"], 1),
        "wasted_s": round(t["wasted"], 1),
        "idle_s": round(max(0.0, billed - sum(t.values())), 1),
        "gpu_utilisation_pct": round(100 * t["gpu"] / billed, 1) if billed else 0.0,
        "frames_per_s": round(processed_ok * SCALE / makespan, 1) if makespan else 0.0,
        "cost_usd": round(cost, 4),
        "usd_per_million_frames": round(cost / (processed_ok * SCALE) * 1e6, 2) if processed_ok else 0.0,
        "effective_batch": batch_cap,
        "duplicate_writes_absorbed": store.duplicate_writes - dups_before,
        **counts,
    }
    return {"config": asdict(cfg), "report": report, "events": events, "spans": spans}


def plan(model: str, deadline_s: float) -> dict:
    """Sweep pool shapes without running the model and pick the cheapest that meets the deadline."""
    rows = []
    for workers in (1, 2, 4, 6, 8):
        for batch in (4, 8, 16, 24, 32):
            if batch_gb(REGISTRY[model], batch) > GPU_GB:
                continue
            r = run(Config(model=model, workers=workers, batch_size=batch, faults=False), predict=False)["report"]
            rows.append(
                {
                    "workers": workers,
                    "batch_size": batch,
                    "makespan_s": r["makespan_s"],
                    "cost_usd": r["cost_usd"],
                    "gpu_utilisation_pct": r["gpu_utilisation_pct"],
                    "meets_deadline": r["makespan_s"] <= deadline_s,
                }
            )
    ok = [r for r in rows if r["meets_deadline"]]
    best = min(ok, key=lambda r: (r["cost_usd"], r["makespan_s"])) if ok else None
    rows.sort(key=lambda r: (not r["meets_deadline"], r["cost_usd"]))
    return {"model": model, "deadline_s": deadline_s, "best": best, "options": rows[:8], "swept": len(rows)}
