from __future__ import annotations

from .model import CLUSTERS, COMPONENTS, PLANS, vkey


CPU_MONTH = 0.031 * 730
GB_MONTH = 3.2


def headroom(cl: dict) -> tuple[int, int]:
    return cl["nodes"] * cl["node_cpu"] - cl["used_cpu"], cl["nodes"] * cl["node_gb"] - cl["used_gb"]


def best_cluster(req: dict) -> str | None:
    c = COMPONENTS[req["component"]]
    cpu, gb, _ = PLANS[req["plan"]]
    best = None
    for cl in CLUSTERS:
        if not (vkey(c["k8s"][0]) <= vkey(cl["k8s"]) <= vkey(c["k8s"][1])):
            continue
        fc, fg = headroom(cl)
        if cpu * req["replicas"] > fc or gb * req["replicas"] > fg:
            continue
        score = min(fc / cl["nodes"] / cl["node_cpu"], fg / cl["nodes"] / cl["node_gb"])
        if best is None or score > best[0]:
            best = (score, cl["name"])
    return best[1] if best else None


def price(req: dict) -> dict:
    cpu, gb, st = PLANS[req["plan"]]
    n = req["replicas"]
    compute = round(n * (cpu * CPU_MONTH + gb * GB_MONTH), 2)
    storage = round(n * st * 0.09, 2)
    backup = round(n * st * 0.03, 2) if req["backups"] else 0.0
    return {"compute": compute, "storage": storage, "backup": backup, "total": round(compute + storage + backup, 2)}


