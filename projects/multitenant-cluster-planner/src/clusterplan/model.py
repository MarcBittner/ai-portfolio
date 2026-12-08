"""Cost, feasibility and host-load arithmetic. Pure functions, no I/O."""

from __future__ import annotations

from clusterplan.data import (
    API_QPS_CAPACITY,
    ETCD_OBJECT_KIB,
    ETCD_QUOTA_MIB,
    GPU_ALLOCATABLE,
    HOST_OBJECT_SHARE,
    HOST_QPS_SHARE,
    MODELS,
    Tenant,
)

VCPU_MONTH = round(0.03 * 730, 2)
GIB_MONTH = round(0.004 * 730, 2)
ISOLATION = {"shared": 30, "vcluster": 60, "kamaji": 85, "dedicated": 100}


def control_plane_resources(model: str, qps: int) -> tuple[float, float]:
    """vCPU and GiB the tenant's control plane consumes on the management side."""
    if model == "shared":
        return 0.1, 0.2
    if model == "vcluster":
        return 0.6 + 0.1 * qps / 100, 1.0
    if model == "kamaji":
        return 2.9 + 0.15 * qps / 100, 6.5
    return 12.0, 48.0


def monthly_cost(model: str, qps: int) -> float:
    vcpu, gib = control_plane_resources(model, qps)
    return round(vcpu * VCPU_MONTH + gib * GIB_MONTH, 2)


def feasibility(t: Tenant, model: str) -> list[str]:
    """Reasons the model cannot host this tenant; empty list means feasible."""
    reasons = []
    if model == "shared" and t.hard_iso:
        reasons.append("hard isolation required: shared kernel and control plane")
    if model == "shared" and t.cluster_scoped:
        reasons.append("needs cluster-scoped CRDs or admission webhooks")
    if model == "vcluster" and t.hard_iso:
        reasons.append("hard isolation required: vcluster shares host nodes")
    return reasons


def recommend(t: Tenant) -> str:
    if t.hard_iso:
        return "dedicated" if t.gpu_quota >= 32 else "kamaji"
    if t.cluster_scoped:
        return "kamaji" if t.qps >= 400 else "vcluster"
    if t.qps >= 400 or t.objects >= 150_000:
        return "vcluster"
    return "shared"


def options(t: Tenant, shared_count: int) -> list[dict]:
    rows = []
    for m in MODELS:
        why = feasibility(t, m)
        rows.append({
            "model": m,
            "feasible": not why,
            "reasons": why,
            "isolation": ISOLATION[m],
            "cost_month": monthly_cost(m, t.qps),
            "tenants_in_failure_domain": shared_count if m == "shared" else 1,
        })
    return rows


def host_load(tenants: list[Tenant]) -> dict:
    qps = sum(t.qps * HOST_QPS_SHARE[t.model] for t in tenants)
    objects = sum(t.objects * HOST_OBJECT_SHARE[t.model] for t in tenants)
    etcd_mib = objects * ETCD_OBJECT_KIB / 1024
    gpus = sum(t.gpu_quota for t in tenants)
    return {
        "host_qps": round(qps, 1),
        "qps_capacity": API_QPS_CAPACITY,
        "qps_util": round(qps / API_QPS_CAPACITY, 3),
        "host_objects": round(objects),
        "etcd_mib": round(etcd_mib, 1),
        "etcd_quota_mib": ETCD_QUOTA_MIB,
        "etcd_util": round(etcd_mib / ETCD_QUOTA_MIB, 3),
        "gpu_quota": gpus,
        "gpu_allocatable": GPU_ALLOCATABLE,
        "total_pods": sum(t.pods for t in tenants),
        "control_plane_cost_month": round(
            sum(monthly_cost(t.model, t.qps) for t in tenants), 2),
    }
