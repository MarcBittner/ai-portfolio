"""One replica at a time under generated load, with a p99 gate. The latency model is a simple queue, not a benchmark."""

from __future__ import annotations

import math
import random

from .policy import capacity_qps
from .spec import Spec

P99_SLO_MS = 250
BASE_P99_MS = 60
FAULTS = {"none": "healthy rollout", "bad-memory-limit": "new values set a 6 GiB memory limit", "slow-disk": "one new replica lands on a degraded volume"}
TICKS_PER_STEP = 4


def _p99(qps: float, capacity: float, penalty: float, rng: random.Random) -> float:
    load = min(qps / capacity, 0.97) if capacity > 0 else 0.97
    return round((BASE_P99_MS / (1 - load) ** 0.8 + penalty) * rng.uniform(0.95, 1.05), 1)


def run(s: Spec, fault: str, seed: int = 7) -> dict:
    rng = random.Random(seed)
    series: list[dict] = []
    events: list[str] = []
    status, upgraded = "succeeded", 0
    total = s.shards * s.replicas

    def tick(down: int, penalty: float, phase: str) -> float:
        t = len(series)
        qps = s.peak_qps * (0.85 + 0.15 * math.sin(t / 3))
        # the shard with a replica down is the one that sets cluster-wide p99
        cap = capacity_qps(s, max(s.replicas - down, 0)) if down else capacity_qps(s)
        p = _p99(qps, cap, penalty, rng)
        series.append({"t": t, "qps": round(qps), "p99": p, "phase": phase})
        return p

    for _ in range(3):
        tick(0, 0, "baseline")
    for shard in range(1, s.shards + 1):
        for rep in range(1, s.replicas + 1):
            pod = f"{s.name}-s{shard}-r{rep}"
            first = upgraded == 0
            events.append(f"drain {pod}; PodDisruptionBudget allows 1")
            bad = fault == "bad-memory-limit" or (fault == "slow-disk" and first)
            breaches = 0
            for i in range(TICKS_PER_STEP):
                penalty = (900 if fault == "bad-memory-limit" else 420) if bad and i >= 1 else 0
                if tick(1, penalty, pod) > P99_SLO_MS:
                    breaches += 1
                if breaches >= 2:
                    break
            if bad and fault == "bad-memory-limit":
                events += [f"{pod}: container terminated, reason=OOMKilled, exitCode=137", f"{pod}: Back-off restarting failed container",
                           f"{pod}: memory limit 6Gi is below server cache size {s.memory_gb // 4}Gi"]
            elif bad:
                events += [f"{pod}: volume write latency 180ms (fleet median 4ms)", f"{pod}: replication queue growing, 214 parts behind"]
            if breaches >= 2:
                status = "rolled-back"
                events.append(f"gate: p99 above {P99_SLO_MS}ms for 2 ticks, halting after {upgraded} of {total} replicas")
                events.append(f"argocd: sync {pod} back to previous revision")
                for _ in range(3):
                    tick(0, 0, "rolled back")
                break
            events.append(f"{pod}: ready, replication caught up")
            upgraded += 1
        if status != "succeeded":
            break
    peak = max(p["p99"] for p in series)
    return {"status": status, "upgraded": upgraded, "total": total, "peak_p99": peak, "slo_ms": P99_SLO_MS, "series": series, "events": events}


SIGNATURES = (
    ("memory-limit-too-low", ("OOMKilled", "below server cache size"),
     "Raise the memory limit above the cache size (or shrink the cache), then re-open the change."),
    ("degraded-volume", ("volume write latency", "replication queue"),
     "Cordon the node, replace the volume and let replication catch up before resuming."),
)


def diagnose(events: list[str]) -> dict:
    for cause, needles, action in SIGNATURES:
        evidence = [e for e in events if any(n in e for n in needles)]
        if all(any(n in e for e in evidence) for n in needles):
            return {"cause": cause, "evidence": evidence[:3], "action": action}
    return {"cause": "unknown", "evidence": [], "action": "No known signature matched: page a human with the event log."}
