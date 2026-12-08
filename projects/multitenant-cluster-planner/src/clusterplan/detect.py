"""Deterministic detectors: the five problem classes the review looks for."""

from __future__ import annotations

from clusterplan.data import (
    API_QPS_CAPACITY,
    ETCD_ALERT,
    GPU_ALLOCATABLE,
    Tenant,
)
from clusterplan.model import host_load


def crd_conflicts(tenants: list[Tenant]) -> list[tuple[str, list[Tenant]]]:
    by_kind: dict[str, dict[str, list[Tenant]]] = {}
    for t in tenants:
        if t.model != "shared":
            continue
        for crd in t.crds:
            kind, version = crd.rsplit("/", 1)
            by_kind.setdefault(kind, {}).setdefault(version, []).append(t)
    return [(kind, [t for ts in versions.values() for t in ts])
            for kind, versions in sorted(by_kind.items()) if len(versions) > 1]


def _version(t: Tenant, kind: str) -> str:
    return next(c for c in t.crds if c.startswith(kind)).rsplit("/", 1)[1]


def detect(tenants: list[Tenant]) -> list[dict]:
    load = host_load(tenants)
    shared = [t for t in tenants if t.model == "shared"]
    found = []
    if load["host_qps"] > API_QPS_CAPACITY:
        top = sorted(shared, key=lambda t: -t.qps)[:3]
        found.append({
            "id": "api-saturation", "severity": "high",
            "title": "API server saturation",
            "evidence": f"host API load {load['host_qps']:.0f} qps vs capacity "
                        f"{API_QPS_CAPACITY} qps ({load['qps_util']:.0%}); top callers "
                        + ", ".join(f"{t.name} {t.qps}" for t in top),
            "tenants": [t.name for t in top],
        })
    if load["etcd_util"] > ETCD_ALERT:
        found.append({
            "id": "etcd-pressure", "severity": "high",
            "title": "etcd approaching quota",
            "evidence": f"{load['host_objects']:,} objects = {load['etcd_mib']:.0f} MiB of "
                        f"{load['etcd_quota_mib']} MiB ({load['etcd_util']:.0%}, alert at "
                        f"{ETCD_ALERT:.0%})",
            "tenants": [t.name for t in sorted(shared, key=lambda t: -t.objects)[:2]],
        })
    for kind, ts in crd_conflicts(tenants):
        found.append({
            "id": "crd-conflict", "severity": "medium",
            "title": "Conflicting CRD versions in one control plane",
            "evidence": f"{kind} installed at different versions by "
                        + ", ".join(f"{t.name} ({_version(t, kind)})" for t in ts),
            "tenants": [t.name for t in ts],
        })
    for t in tenants:
        if t.hard_iso and (t.model in ("shared", "vcluster") or t.nodepool == "gpu-a"):
            found.append({
                "id": "isolation-breach", "severity": "critical",
                "title": "Regulated tenant on shared nodes",
                "evidence": f"{t.name} requires hard isolation but runs as {t.model} on "
                            f"node pool {t.nodepool}, shared with other tenants",
                "tenants": [t.name],
            })
    if load["gpu_quota"] > GPU_ALLOCATABLE:
        found.append({
            "id": "gpu-overcommit", "severity": "medium",
            "title": "GPU quota exceeds allocatable GPUs",
            "evidence": f"quotas total {load['gpu_quota']} GPUs vs {GPU_ALLOCATABLE} "
                        f"allocatable (over by {load['gpu_quota'] - GPU_ALLOCATABLE})",
            "tenants": [t.name for t in sorted(
                (t for t in tenants if t.gpu_quota), key=lambda t: t.priority)[:2]],
        })
    return found
