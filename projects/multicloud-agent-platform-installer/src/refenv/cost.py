"""Sizing, monthly cost and composite uptime. All arithmetic; no model."""

from __future__ import annotations

import math
from itertools import combinations

from . import catalog as C
from .spec import CLOUDS, Service

MINUTES_30D = 43200


def azure_tier(s: Service) -> str:
    return "Standard" if s.slo >= 99.9 else "Free"


def size(s: Service) -> dict:
    """Cheapest node size and count that fits the pods with allocatable headroom; same shape on every cloud."""
    cpu_need = s.replicas * s.cpu_request
    mem_need = s.replicas * s.mem_request_mb / 1024
    best = None
    for vcpu in sorted(C.NODE):
        nodes = max(C.MIN_NODES if s.replicas >= 2 else 1, math.ceil(cpu_need / (vcpu * C.ALLOCATABLE)), math.ceil(mem_need / (vcpu * C.GB_PER_VCPU * C.ALLOCATABLE)))
        total = nodes * C.NODE[vcpu]["aws"][1]
        if s.cpu_request > vcpu * C.ALLOCATABLE:
            continue
        if best is None or total < best[0]:
            best = (total, vcpu, nodes)
    if best is None:
        raise ValueError("a single pod does not fit the largest node size")
    return {"vcpu": best[1], "nodes": best[2]}


def gcp_layout(nodes: int) -> tuple[int, int]:
    """Zonal node pools need the same count per zone: (zones, nodes per zone)."""
    zones = 2 if nodes % 2 == 0 else 3
    return zones, -(-nodes // zones)


def cloud_cost(s: Service, cloud: str) -> dict:
    sz = size(s)
    if cloud == "gcp":
        zones, per = gcp_layout(sz["nodes"])
        sz = {**sz, "nodes": zones * per}
    itype, price = C.NODE[sz["vcpu"]][cloud]
    cp = C.CONTROL_PLANE["azure_standard" if azure_tier(s) == "Standard" else "azure_free"] if cloud == "azure" else C.CONTROL_PLANE[cloud]
    lines = {
        "control plane": cp,
        f"nodes ({sz['nodes']} x {itype})": round(sz["nodes"] * price, 2),
        "load balancer": C.LOAD_BALANCER[cloud],
        "NAT": C.NAT[cloud],
    }
    if s.storage_gb:
        lines[f"storage ({s.storage_gb} GB)"] = round(s.storage_gb * C.STORAGE_GB[cloud], 2)
    if s.queue:
        lines[f"queue ({C.QUEUE_NAME[cloud]})"] = C.QUEUE[cloud]
    return {"cloud": cloud, "service": C.K8S[cloud], "instance_type": itype, "nodes": sz["nodes"], "vcpu": sz["vcpu"], "lines": lines, "monthly": round(math.fsum(lines.values()), 2)}


def cluster_availability(s: Service, cloud: str) -> float:
    cp = C.UNSUPPORTED_SLA if cloud == "azure" and azure_tier(s) == "Free" else C.CP_SLA
    return cp * (C.SPREAD if s.replicas >= 2 else C.SINGLE_REPLICA)


def availability(s: Service, clouds: list[str]) -> float:
    fail = math.prod(1 - cluster_availability(s, c) for c in clouds)
    return (1 - fail) * (C.DNS_FAILOVER if len(clouds) > 1 else 1.0)


def evaluate(s: Service, clouds: list[str] | None = None) -> dict:
    clouds = clouds or s.clouds
    per = [cloud_cost(s, c) for c in clouds]
    avail = availability(s, clouds)
    return {
        "clouds": clouds,
        "per_cloud": per,
        "monthly": round(math.fsum(p["monthly"] for p in per), 2),
        "budget": s.budget_usd,
        "availability": round(avail * 100, 4),
        "slo": s.slo,
        "downtime_min_30d": round((1 - avail) * MINUTES_30D, 1),
        "allowed_min_30d": round((1 - s.slo / 100) * MINUTES_30D, 1),
        "per_cloud_availability": {c: round(cluster_availability(s, c) * 100, 4) for c in clouds},
        "notes": C.NOTES,
    }


def meets(s: Service, clouds: list[str]) -> bool:
    ev = evaluate(s, clouds)
    return ev["availability"] >= s.slo and ev["monthly"] <= s.budget_usd


def cheapest_subset(s: Service) -> list[str] | None:
    """Cheapest set of clouds that meets both the SLO and the budget; ties go to fewer clouds."""
    best = None
    for n in range(1, len(CLOUDS) + 1):
        for combo in combinations(CLOUDS, n):
            if meets(s, list(combo)):
                cost = evaluate(s, list(combo))["monthly"]
                if best is None or cost < best[0]:
                    best = (cost, list(combo))
    return best[1] if best else None
