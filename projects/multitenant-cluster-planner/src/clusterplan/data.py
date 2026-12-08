"""Synthetic environment: one shared GPU cluster hosting eight tenants as namespaces."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

API_QPS_CAPACITY = 1600
API_QPS_TARGET = 0.95
ETCD_QUOTA_MIB = 2048
ETCD_OBJECT_KIB = 3.5
ETCD_ALERT = 0.85
GPU_ALLOCATABLE = 96
MODELS = ("shared", "vcluster", "kamaji", "dedicated")

HOST_QPS_SHARE = {"shared": 1.0, "vcluster": 0.1, "kamaji": 0.0, "dedicated": 0.0}
HOST_OBJECT_SHARE = {"shared": 1.0, "vcluster": 0.3, "kamaji": 0.0, "dedicated": 0.0}

MAX_BLAST_TENANTS = 2
MAX_BLAST_PODS_PCT = 35.0
MAX_BLAST_GPU_PCT = 25.0


@dataclass
class Tenant:
    name: str
    kind: str
    pods: int
    qps: int
    objects: int
    gpu_quota: int
    priority: int
    hard_iso: bool = False
    cluster_scoped: bool = False
    crds: list[str] = field(default_factory=list)
    model: str = "shared"
    nodepool: str = "shared-pool"

    def to_dict(self) -> dict:
        return asdict(self)


def seed() -> list[Tenant]:
    return [
        Tenant("atlas-training", "ML training", 420, 520, 90_000, 48, 9,
               cluster_scoped=True, crds=["trainingjobs.kubeflow.example/v1"],
               nodepool="gpu-a"),
        Tenant("beacon-inference", "model serving", 300, 310, 60_000, 24, 8,
               cluster_scoped=True, crds=["inferenceservices.serving.example/v1beta1"],
               nodepool="gpu-a"),
        Tenant("cobalt-health", "regulated workloads", 90, 120, 25_000, 8, 10,
               hard_iso=True, nodepool="gpu-a"),
        Tenant("delta-ci", "CI runners", 600, 700, 210_000, 0, 3),
        Tenant("ember-research", "research notebooks", 150, 180, 40_000, 16, 5,
               cluster_scoped=True, crds=["inferenceservices.serving.example/v1alpha2"],
               nodepool="gpu-a"),
        Tenant("flux-batch", "preemptible batch", 200, 140, 55_000, 12, 1, nodepool="gpu-a"),
        Tenant("grove-saas", "customer web apps", 120, 90, 30_000, 0, 7),
        Tenant("harbor-internal", "internal tooling", 60, 40, 12_000, 0, 2),
    ]
