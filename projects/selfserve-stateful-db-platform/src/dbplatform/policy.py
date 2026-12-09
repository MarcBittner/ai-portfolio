"""Platform guardrails and the monthly estimate. Verdicts come from here, never from the model."""

from __future__ import annotations

from .spec import Spec

QPS_PER_REPLICA_PER_32GB = 400
HEADROOM = 0.7
DISK_USD_PER_GB = 0.10
GB_RAM_USD_MONTH = {"aws": 5.8, "gcp": 5.5, "azure": 5.9}


def capacity_qps(s: Spec, replicas_up: int | None = None) -> float:
    return QPS_PER_REPLICA_PER_32GB * (s.memory_gb / 32) * s.shards * (s.replicas if replicas_up is None else replicas_up)


def monthly_usd(s: Spec) -> int:
    nodes = s.shards * s.replicas
    return round(nodes * (s.memory_gb * GB_RAM_USD_MONTH[s.cloud] + s.disk_gb * DISK_USD_PER_GB))


def check(s: Spec) -> list[dict]:
    out: list[dict] = []

    def add(level: str, rule: str, why: str, fix: dict | None = None) -> None:
        out.append({"level": level, "rule": rule, "why": why, "fix": fix or {}})

    if s.exposure == "public":
        add("block", "no-public-database", "Database ports are never exposed to the internet; use the private endpoint.", {"exposure": "private"})
    if s.env == "prod" and s.replicas < 3:
        add("block", "prod-needs-3-replicas", f"Production needs 3 replicas across 3 zones; {s.replicas} would not survive a zone loss during a rollout.", {"replicas": 3})
    if s.env == "staging" and s.replicas < 2:
        add("warn", "staging-single-replica", "One replica means every rollout is an outage.", {"replicas": 2})
    survivors = max(s.replicas - 1, 0)
    if s.replicas > 1 and s.peak_qps > capacity_qps(s, survivors) * HEADROOM:
        add("block", "headroom-during-rollout",
            f"With one replica per shard down, capacity is {capacity_qps(s, survivors):.0f} QPS; peak {s.peak_qps} needs it under {HEADROOM:.0%}.",
            _grow(s))
    elif s.peak_qps > capacity_qps(s) * HEADROOM:
        add("block", "undersized", f"Peak {s.peak_qps} QPS exceeds {HEADROOM:.0%} of the {capacity_qps(s):.0f} QPS capacity.", _grow(s))
    if s.env == "dev" and monthly_usd(s) > 3000:
        add("block", "dev-budget", f"Dev clusters are capped at $3000 a month; this one is ${monthly_usd(s)}.", {"shards": 1, "replicas": 1, "memory_gb": 32})
    if s.retention_days > 365:
        add("warn", "long-retention", "Over a year of retention should move cold partitions to object storage.")
    return out


def _grow(s: Spec) -> dict:
    replicas = max(s.replicas, 3 if s.env == "prod" else 2)
    mem, shards = s.memory_gb, s.shards
    while s.peak_qps > QPS_PER_REPLICA_PER_32GB * (mem / 32) * shards * (replicas - 1) * HEADROOM:
        if mem < 128:
            mem *= 2
        elif shards < 12:
            shards += 1
        else:
            break
    return {"replicas": replicas, "memory_gb": mem, "shards": shards}


def blocked(findings: list[dict]) -> bool:
    return any(f["level"] == "block" for f in findings)
