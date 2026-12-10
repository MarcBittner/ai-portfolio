"""Routing, capacity, cost and per-tenant limits. Every number on the page comes from here."""
import math

HOURS = 730
SECONDS = HOURS * 3600
UTILISATION = 0.65

STEPS = {
    "doc": {"name": "Document check", "min_accuracy": 0.960},
    "face": {"name": "Face match", "min_accuracy": 0.985},
    "live": {"name": "Liveness", "min_accuracy": 0.975},
    "review": {"name": "Case summary (LLM)", "min_accuracy": 0.900},
}

# Illustrative figures for synthetic workloads, not vendor prices.
OPTIONS = [
    {"id": "doc-gpu", "step": "doc", "name": "Large vision model, EKS GPU", "accuracy": 0.982, "p95_ms": 420, "rps": 22, "hourly": 1.21, "per_1k": 0.0, "regions": ["us", "eu"]},
    {"id": "doc-small", "step": "doc", "name": "Distilled model, EKS GPU", "accuracy": 0.967, "p95_ms": 260, "rps": 55, "hourly": 0.53, "per_1k": 0.0, "regions": ["us", "eu"]},
    {"id": "doc-cpu", "step": "doc", "name": "Quantised model, EKS CPU", "accuracy": 0.941, "p95_ms": 900, "rps": 6, "hourly": 0.17, "per_1k": 0.0, "regions": ["us", "eu"]},
    {"id": "face-gpu", "step": "face", "name": "Embedding model, EKS GPU", "accuracy": 0.993, "p95_ms": 180, "rps": 90, "hourly": 0.53, "per_1k": 0.0, "regions": ["us", "eu"]},
    {"id": "face-lambda", "step": "face", "name": "Compact embedding, Lambda", "accuracy": 0.987, "p95_ms": 520, "rps": None, "hourly": 0.0, "per_1k": 0.09, "regions": ["us", "eu"]},
    {"id": "live-gpu", "step": "live", "name": "Video liveness model, EKS GPU", "accuracy": 0.988, "p95_ms": 540, "rps": 18, "hourly": 1.21, "per_1k": 0.0, "regions": ["us", "eu"]},
    {"id": "live-frames", "step": "live", "name": "Key-frame model, EKS GPU", "accuracy": 0.977, "p95_ms": 310, "rps": 44, "hourly": 0.53, "per_1k": 0.0, "regions": ["us", "eu"]},
    {"id": "review-large", "step": "review", "name": "Large LLM, managed API (US only)", "accuracy": 0.955, "p95_ms": 2600, "rps": None, "hourly": 0.0, "per_1k": 9.0, "regions": ["us"]},
    {"id": "review-small", "step": "review", "name": "Small LLM, managed API", "accuracy": 0.912, "p95_ms": 1100, "rps": None, "hourly": 0.0, "per_1k": 1.1, "regions": ["us", "eu"]},
]
BY_ID = {o["id"]: o for o in OPTIONS}

# monthly = verifications a month; review_share = share that needs a written case summary.
TENANTS = [
    {"id": "bank", "name": "Retail bank", "region": "eu", "monthly": 2_400_000, "peak_tps": 14, "limit_tps": 25, "slo_ms": 1500, "review_share": 0.04, "budget": 1200},
    {"id": "travel", "name": "Travel marketplace", "region": "us", "monthly": 5_200_000, "peak_tps": 31, "limit_tps": 60, "slo_ms": 700, "review_share": 0.02, "budget": 2500},
    {"id": "gaming", "name": "Gaming operator", "region": "us", "monthly": 1_100_000, "peak_tps": 9, "limit_tps": 20, "slo_ms": 600, "review_share": 0.01, "budget": 600},
    {"id": "fintech", "name": "Fintech lender", "region": "us", "monthly": 600_000, "peak_tps": 4, "limit_tps": 10, "slo_ms": 3000, "review_share": 0.15, "budget": 500},
]


def eligible(option: dict, tenant: dict) -> list[str]:
    """Reasons this option cannot serve this tenant; empty means it can."""
    why = []
    floor = STEPS[option["step"]]["min_accuracy"]
    if option["accuracy"] < floor:
        why.append(f"accuracy {option['accuracy']:.1%} is under the {floor:.1%} floor")
    if tenant["region"] not in option["regions"]:
        why.append(f"not available in the {tenant['region'].upper()} region, where this tenant's data must stay")
    # The case summary runs after the decision, so the verification latency target does not apply to it.
    if option["step"] != "review" and option["p95_ms"] > tenant["slo_ms"]:
        why.append(f"p95 {option['p95_ms']} ms misses the {tenant['slo_ms']} ms target")
    return why


def volume(step: str, tenant: dict) -> float:
    return tenant["monthly"] * (tenant["review_share"] if step == "review" else 1.0)


def pooled_cost_per_1k(option: dict) -> float:
    """Unit cost on a shared pool at target utilisation, or the metered price."""
    if option["rps"] is None:
        return option["per_1k"]
    return option["hourly"] / (option["rps"] * UTILISATION * 3600) * 1000


def route(tenant: dict, forced: dict | None = None) -> dict:
    """Cheapest eligible option per step. `forced` pins a step, used to price a proposed change."""
    picks = {}
    for step in STEPS:
        options = [o for o in OPTIONS if o["step"] == step]
        if forced and step in forced:
            o = BY_ID[forced[step]]
            picks[step] = {"option": o["id"], "problems": eligible(o, tenant)}
            continue
        ok = [o for o in options if not eligible(o, tenant)]
        best = min(ok, key=pooled_cost_per_1k) if ok else None
        picks[step] = {"option": best["id"] if best else None, "problems": [] if best else ["no option meets the targets"]}
    return picks


def plan(spikes: dict | None = None, forced: dict | None = None, limits_on: bool = True) -> dict:
    spikes = spikes or {}
    demand: dict[str, float] = {}
    rows, used = [], []
    for t in TENANTS:
        mult = spikes.get(t["id"], 1.0)
        offered = t["peak_tps"] * mult
        admitted = min(offered, t["limit_tps"]) if limits_on else offered
        picks = route(t, forced)
        for step, p in picks.items():
            if p["option"]:
                share = t["review_share"] if step == "review" else 1.0
                demand[p["option"]] = demand.get(p["option"], 0.0) + admitted * share
        used.append((t, offered, admitted, picks))

    pools = {}
    for oid, tps in demand.items():
        o = BY_ID[oid]
        if o["rps"] is None:
            pools[oid] = {"replicas": 0, "monthly": 0.0, "peak_tps": round(tps, 2)}
            continue
        # Two replicas minimum for availability.
        n = max(2, math.ceil(tps / (o["rps"] * UTILISATION)))
        pools[oid] = {"replicas": n, "monthly": n * o["hourly"] * HOURS, "peak_tps": round(tps, 2)}

    # A shared pool's bill is split by each tenant's share of its monthly requests.
    requests: dict[str, float] = {}
    for t, _, _, picks in used:
        for step, p in picks.items():
            if p["option"]:
                requests[p["option"]] = requests.get(p["option"], 0.0) + volume(step, t)

    for t, offered, admitted, picks in used:
        cost, steps = 0.0, []
        for step, p in picks.items():
            oid = p["option"]
            c = 0.0
            if oid:
                o = BY_ID[oid]
                v = volume(step, t)
                c = v / 1000 * o["per_1k"] if o["rps"] is None else pools[oid]["monthly"] * v / requests[oid]
            cost += c
            steps.append({"step": step, "step_name": STEPS[step]["name"], "option": oid,
                          "option_name": BY_ID[oid]["name"] if oid else "none", "monthly": round(c), "problems": p["problems"]})
        rows.append({"id": t["id"], "name": t["name"], "region": t["region"], "slo_ms": t["slo_ms"],
                     "offered_tps": round(offered, 1), "admitted_tps": round(admitted, 1), "limit_tps": t["limit_tps"],
                     "rejected_tps": round(offered - admitted, 1), "monthly": round(cost), "budget": t["budget"],
                     "over_budget": cost > t["budget"], "per_1k": round(cost / t["monthly"] * 1000, 3), "steps": steps})
    total = math.fsum(r["monthly"] for r in rows)
    return {"tenants": rows, "total": round(total), "limits_on": limits_on,
            "replicas": sum(p["replicas"] for p in pools.values()),
            "pools": [{"option": k, "name": BY_ID[k]["name"], **v, "monthly": round(v["monthly"])} for k, v in sorted(pools.items())]}


def baseline_total() -> int:
    """One large model per step for everyone: the starting point the routed plan is compared with."""
    return plan(forced={"doc": "doc-gpu", "face": "face-gpu", "live": "live-gpu", "review": "review-large"})["total"]
