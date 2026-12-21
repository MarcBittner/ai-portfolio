from __future__ import annotations

from drainplan.fleet import Node, Workload


def _eligible(n: Node, w: Workload) -> bool:
    if n.state != "ready" or n.vram < w.min_vram or n.region not in w.regions:
        return False
    if n.capacity == "spot" and not w.spot_ok:
        return False
    return n.free >= w.gpus_per_replica


def place(nodes: list[Node], wls: list[Workload], strategy: str = "cost") -> dict:
    for n in nodes:
        n.used, n.pods = 0, []
    unplaced: list[dict] = []
    for w in sorted(wls, key=lambda x: (-x.priority, -x.gpus_per_replica)):
        for r in range(w.replicas):
            cand = [n for n in nodes if _eligible(n, w)]
            if not cand:
                unplaced.append({"workload": w.id, "replica": r, "reason": reason(nodes, w)})
                continue
            if strategy == "cost":
                n = min(cand, key=lambda x: (x.price * w.gpus_per_replica, x.free - w.gpus_per_replica, x.id))
            else:
                n = max(cand, key=lambda x: (x.free / x.gpus, x.gpus, x.id))
            n.used += w.gpus_per_replica
            n.pods.append(f"{w.id}-{r}")
    return {"strategy": strategy, "metrics": metrics(nodes), "unplaced": unplaced}


def reason(nodes: list[Node], w: Workload) -> str:
    ok_vram = [n for n in nodes if n.state == "ready" and n.vram >= w.min_vram and n.region in w.regions]
    if not ok_vram:
        return f"no ready node in {'/'.join(w.regions)} with {w.min_vram} GB per GPU"
    if not w.spot_ok and all(n.capacity == "spot" for n in ok_vram):
        return "only spot capacity fits and this workload is not spot-tolerant"
    return f"matching nodes are full (need {w.gpus_per_replica} free GPU)"


def metrics(nodes: list[Node]) -> dict:
    live = [n for n in nodes if n.state == "ready"]
    total = sum(n.gpus for n in live)
    used = sum(n.used for n in live)
    spend = sum(n.used * n.price for n in live)
    return {
        "gpus_total": sum(n.gpus for n in nodes), "gpus_schedulable": total, "gpus_used": used,
        "utilization_pct": round(100 * used / total, 1) if total else 0.0,
        "spend_per_hr": round(spend, 2),
        "cost_per_used_gpu_hr": round(spend / used, 3) if used else 0.0,
        "by_capacity": {c: sum(n.used for n in live if n.capacity == c) for c in ("on-prem", "on-demand", "spot")},
    }


def compare(nodes: list[Node], wls: list[Workload]) -> dict:
    base = place(nodes, wls, "spread")
    mine = place(nodes, wls, "cost")
    b, m = base["metrics"], mine["metrics"]
    saved = round(100 * (1 - m["cost_per_used_gpu_hr"] / b["cost_per_used_gpu_hr"]), 1) if b["cost_per_used_gpu_hr"] else 0.0
    return {"baseline": base, "placement": mine, "cost_per_gpu_hr_saved_pct": saved}


def preempt(nodes: list[Node], wls: list[Workload], region: str) -> dict:
    before = place(nodes, wls, "cost")
    hit = [n for n in nodes if n.capacity == "spot" and n.region == region and n.state == "ready"]
    displaced = sorted(p for n in hit for p in n.pods)
    for n in hit:
        n.state = "preempted"
    after = place(nodes, wls, "cost")
    return {"region": region, "nodes_reclaimed": [n.id for n in hit], "displaced_pods": displaced,
            "before": before["metrics"], "after": after["metrics"], "unplaced": after["unplaced"]}
