"""Replay one day of load against node pools in 5-minute steps."""

from __future__ import annotations

import math

import yaml
from pydantic import BaseModel, Field, model_validator

STEP = 5
STEPS = 24 * 60 // STEP
# Held back on every node for the kubelet and daemonsets.
RESERVED_CPU, RESERVED_MEM = 0.5, 2.0
SCALE_DOWN_AFTER = 2


class Pool(BaseModel):
    name: str
    vcpu: int = Field(gt=0, le=512)
    mem_gb: float = Field(gt=0, le=4096)
    hourly_usd: float = Field(ge=0)
    min: int = Field(ge=0, le=500)
    max: int = Field(ge=1, le=500)
    boot_minutes: int = Field(default=5, ge=0, le=60)
    headroom_nodes: int = Field(default=0, ge=0, le=20)
    spot: bool = False


class Workload(BaseModel):
    name: str
    pool: str
    cpu: float = Field(gt=0)
    mem_gb: float = Field(gt=0)
    cpu_used_p95: float = Field(gt=0)
    rps_per_pod: float = Field(gt=0)
    min_replicas: int = Field(ge=1, le=1000)
    max_replicas: int = Field(ge=1, le=1000)
    pdb_min_available: int = Field(default=0, ge=0)
    critical: bool = False
    rps_by_hour: list[float] = Field(min_length=24, max_length=24)


class Cluster(BaseModel):
    title: str
    pools: list[Pool] = Field(min_length=1, max_length=8)
    workloads: list[Workload] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def consistent(self):
        pools = {p.name: p for p in self.pools}
        if len(pools) != len(self.pools):
            raise ValueError("pool names must be unique")
        if len({w.name for w in self.workloads}) != len(self.workloads):
            raise ValueError("workload names must be unique")
        for p in self.pools:
            if p.min > p.max:
                raise ValueError(f"pool {p.name}: min is above max")
        for w in self.workloads:
            p = pools.get(w.pool)
            if p is None:
                raise ValueError(f"workload {w.name}: unknown pool {w.pool}")
            if w.cpu > p.vcpu - RESERVED_CPU or w.mem_gb > p.mem_gb - RESERVED_MEM:
                raise ValueError(f"workload {w.name}: one pod does not fit on a {p.name} node")
            if w.min_replicas > w.max_replicas:
                raise ValueError(f"workload {w.name}: min_replicas is above max_replicas")
        return self


def parse(text: str) -> Cluster:
    doc = yaml.safe_load(text)
    if not isinstance(doc, dict):
        raise ValueError("the document must be a YAML mapping")
    return Cluster.model_validate(doc)


def replicas(w: Workload, step: int) -> int:
    hour, frac = divmod(step * STEP / 60, 1)
    a, b = w.rps_by_hour[int(hour) % 24], w.rps_by_hour[(int(hour) + 1) % 24]
    rps = a + (b - a) * frac
    return max(w.min_replicas, min(w.max_replicas, math.ceil(rps / w.rps_per_pod)))


def pack(pool: Pool, pods: list[tuple[float, float]], limit: int) -> tuple[int, int]:
    """First-fit decreasing. Returns (nodes used, pods left unplaced) with at most `limit` nodes."""
    nodes: list[list[float]] = []
    left = 0
    for cpu, mem in sorted(pods, reverse=True):
        for n in nodes:
            if n[0] >= cpu - 1e-9 and n[1] >= mem - 1e-9:
                n[0] -= cpu
                n[1] -= mem
                break
        else:
            if len(nodes) < limit:
                nodes.append([pool.vcpu - RESERVED_CPU - cpu, pool.mem_gb - RESERVED_MEM - mem])
            else:
                left += 1
    return len(nodes), left


def simulate_pool(cluster: Cluster, pool: Pool) -> dict:
    ws = [w for w in cluster.workloads if w.pool == pool.name]
    drain_blocked = any(w.pdb_min_available >= w.min_replicas for w in ws)
    demand = []
    for s in range(STEPS):
        pods = [(w.cpu, w.mem_gb) for w in ws for _ in range(replicas(w, s))]
        demand.append((pods, pack(pool, pods, 10_000)[0]))

    ready = max(pool.min, min(pool.max, demand[0][1] + pool.headroom_nodes))
    booting: list[int] = []
    low = 0
    needed_s, ready_s = [], []
    pending_pod_minutes = node_steps = 0
    used_cpu = 0.0
    for s, (pods, needed) in enumerate(demand):
        ready += booting.count(s)
        booting = [t for t in booting if t != s]
        target = max(pool.min, min(pool.max, needed + pool.headroom_nodes))
        have = ready + len(booting)
        if target > have:
            at = s + math.ceil(pool.boot_minutes / STEP)
            if at == s:
                ready += target - have
            else:
                booting += [at] * (target - have)
            low = 0
        elif target < ready and not drain_blocked:
            low += 1
            if low > SCALE_DOWN_AFTER:
                ready = target
                low = 0
        else:
            low = 0
        pending_pod_minutes += pack(pool, pods, ready)[1] * STEP
        node_steps += ready + len(booting)
        used_cpu += sum(w.cpu_used_p95 * replicas(w, s) for w in ws)
        needed_s.append(needed)
        ready_s.append(ready)
    node_hours = node_steps * STEP / 60
    bought_cpu_steps = node_steps * pool.vcpu
    return {
        "pool": pool.name,
        "needed": needed_s,
        "ready": ready_s,
        "peak_needed": max(needed_s),
        "peak_ready": max(ready_s),
        "pending_pod_minutes": pending_pod_minutes,
        "node_hours": round(node_hours, 1),
        "cost_usd_day": round(node_hours * pool.hourly_usd, 2),
        "cpu_used_pct": round(100 * used_cpu / bought_cpu_steps) if bought_cpu_steps else 0,
        "drain_blocked": drain_blocked,
    }


def simulate(cluster: Cluster) -> dict:
    pools = [simulate_pool(cluster, p) for p in cluster.pools]
    return {
        "pools": pools,
        "pending_pod_minutes": sum(p["pending_pod_minutes"] for p in pools),
        "cost_usd_day": round(math.fsum(p["cost_usd_day"] for p in pools), 2),
    }
