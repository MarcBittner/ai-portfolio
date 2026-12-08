"""Synthetic three-pool cluster and a gang scheduler: a tensor-parallel group must land on one node."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from . import sizing

TENANT_QUOTA = {"search": 16, "support": 8, "research": 12, "ads": 12}

POOLS = [
    ("aws", "aws-a100", "A100-80G", 3, 8),
    ("gcp", "gcp-h100", "H100-80G", 2, 8),
    ("onprem", "onprem-l40s", "L40S-48G", 3, 4),
]


@dataclass
class Pod:
    service: str
    tenant: str
    idx: int
    gpus: int
    rev: str


@dataclass
class Node:
    id: str
    pool: str
    gpu: str
    total: int
    healthy: bool = True
    cordoned: bool = False
    xid: int = 0
    pods: list[Pod] = field(default_factory=list)

    @property
    def free(self) -> int:
        return self.total - sum(p.gpus for p in self.pods)

    @property
    def schedulable(self) -> bool:
        return self.healthy and not self.cordoned


@dataclass
class Cluster:
    nodes: list[Node]
    services: dict[str, dict] = field(default_factory=dict)

    def node(self, nid: str) -> Node:
        return next(n for n in self.nodes if n.id == nid)

    def used(self, tenant: str) -> int:
        return sum(p.gpus for n in self.nodes for p in n.pods if p.tenant == tenant)

    def pods_of(self, service: str) -> list[tuple[Node, Pod]]:
        return [(n, p) for n in self.nodes for p in n.pods if p.service == service]

    def copy(self) -> Cluster:
        return copy.deepcopy(self)

    def snapshot(self) -> list[dict]:
        return [dict(id=n.id, pool=n.pool, gpu=n.gpu, total=n.total, free=n.free, healthy=n.healthy, cordoned=n.cordoned, xid=n.xid,
                     pods=[dict(service=p.service, tenant=p.tenant, gpus=p.gpus) for p in n.pods]) for n in self.nodes]


def build(preload: bool = True) -> Cluster:
    nodes = [Node(f"{prefix}-{i + 1}", pool, gpu, per) for pool, prefix, gpu, count, per in POOLS for i in range(count)]
    c = Cluster(nodes)
    if preload:
        for i in range(3):
            for k in range(3):
                c.nodes[i].pods.append(Pod("ads-ranker", "ads", i * 3 + k, 1, "base"))
        for k in range(2):
            c.nodes[5].pods.append(Pod("search-chat", "search", k, 1, "base"))
        c.services["ads-ranker"] = dict(name="ads-ranker", tenant="ads", model="llama-3.1-8b", replicas=9, tensorParallelSize=1, gpuType="A100-80G",
                                        maxModelLen=8192, gpuMemoryUtilization=0.9, quantization="none", expectedConcurrency=20, avgContextTokens=2000)
        c.services["search-chat"] = dict(name="search-chat", tenant="search", model="llama-3.1-8b", replicas=2, tensorParallelSize=1, gpuType="L40S-48G",
                                         maxModelLen=8192, gpuMemoryUtilization=0.9, quantization="none", expectedConcurrency=16, avgContextTokens=2000)
    return c


def place(c: Cluster, name: str, tenant: str, count: int, gpus: int, gpu_type: str, rev: str, start: int = 0) -> tuple[int, list[str]]:
    placed, notes = 0, []
    for i in range(count):
        cands = [n for n in c.nodes if n.gpu == gpu_type and n.schedulable and n.free >= gpus]
        if not cands:
            break
        spread = {n.id for n, _ in c.pods_of(name)}
        cands.sort(key=lambda n: (n.id in spread, n.free, n.id))
        cands[0].pods.append(Pod(name, tenant, start + i, gpus, rev))
        placed += 1
    if placed < count:
        pool = [n for n in c.nodes if n.gpu == gpu_type]
        free = {n.id: n.free for n in pool if n.schedulable}
        total_free = sum(free.values())
        notes.append(f"0/{len(pool)} {gpu_type} nodes can host a group of {gpus} GPUs ({total_free} GPUs free across schedulable nodes, largest hole "
                     f"{max(free.values(), default=0)}): {placed}/{count} replicas placed")
    return placed, notes


def candidate_types(spec: dict) -> list[str]:
    if spec.get("gpuType"):
        return [spec["gpuType"]]
    return [g for g in sizing.COST_ORDER if spec.get("quantization") != "fp8" or sizing.GPUS[g]["fp8"]]
