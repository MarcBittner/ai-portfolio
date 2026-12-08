"""Initiatives scored from the analyses, ranked by weights, with a design-doc skeleton. Code decides the order and every number."""

from __future__ import annotations

import math

from . import analysis as an
from . import fleet as fl

PRESETS = {"balanced": (1, 1, 1), "finance": (4, 1, 1), "reliability": (1, 4, 1), "security": (1, 1, 4)}
AFTER = {"commit": ["rightsize", "spot"]}


def initiatives() -> list[dict]:
    c, up, ids, bud = an.cost(), an.upgrades(), an.identity(), an.budgets()
    rel_up = sum(10 if r["urgent"] else 2 * r["skew"] for r in up["clusters"] if r["skew"] > 0)
    no_slo = [b for b in bud if b["status"] == "no_slo" and fl.CLUSTERS[b["cluster"]]["env"] == "prod"]
    watch = [b for b in bud if b["status"] in ("frozen", "watch")]
    return [
        {"id": "upgrade", "short": "the gated fleet upgrade", "title": "Upgrade the fleet to the current version in gated waves", "usd": 0, "reliability": rel_up, "security": 0, "weeks": 6,
         "detail": f"{len(up['waves'])} clusters behind, {len(up['urgent'])} within 60 days of end of support"},
        {"id": "rightsize", "short": "right-sizing CPU requests", "title": "Right-size CPU requests to 65% target utilisation", "usd": c["rightsize_usd"], "reliability": 0, "security": 0,
         "weeks": 3, "detail": f"{sum(t['rightsize_usd'] > 0 for t in c['tenants'])} tenants over-request"},
        {"id": "spot", "short": "spot capacity for tier 2-3 work", "title": "Move tier 2-3 stateless work half onto spot", "usd": c["spot_usd"], "reliability": -2, "security": 0, "weeks": 4,
         "detail": "excludes tier-1 tenants and anything not marked spot-safe"},
        {"id": "commit", "short": "the commitment top-up", "title": "Top up the savings commitment to 70% of steady on-demand", "usd": c["commit_usd"], "reliability": 0, "security": 0,
         "weeks": 1, "detail": f"buy {c['commit_add_usd']} more per month after sizing is done"},
        {"id": "identity", "short": "the workload-identity migration", "title": "Replace static keys and shared roles with workload identity", "usd": 0, "reliability": 0,
         "security": sum(f["points"] for f in ids), "weeks": 8, "detail": f"{len(ids)} findings across {len({f['tenant'] for f in ids})} tenants"},
        {"id": "slo", "short": "SLOs with an error-budget freeze policy", "title": "SLOs and an error-budget freeze policy for every prod tenant", "usd": 0, "reliability": 8 * len(no_slo) + 3 * len(watch),
         "security": 0, "weeks": 3, "detail": f"{len(no_slo)} prod tenants have no SLO, {len(watch)} are at or below 25% budget"},
    ]


def rank(weights: tuple[float, float, float]) -> list[dict]:
    items = initiatives()
    w = [max(0.0, float(x)) for x in weights]
    if sum(w) == 0:
        w = [1.0, 1.0, 1.0]
    top = [max(1, max(i["usd"] for i in items)), max(1, max(i["reliability"] for i in items)), max(1, max(i["security"] for i in items))]
    for i in items:
        val = (w[0] * 100 * i["usd"] / top[0] + w[1] * 100 * i["reliability"] / top[1] + w[2] * 100 * i["security"] / top[2]) / sum(w)
        i["value"] = round(val, 1)
        i["score"] = round(val / i["weeks"], 2)
    items.sort(key=lambda i: (-i["score"], i["weeks"], i["id"]))
    ordered = list(items)
    placed = [i["id"] for i in ordered]
    for late, needs in AFTER.items():
        pos = max(placed.index(n) for n in needs)
        if placed.index(late) < pos:
            it = ordered.pop(placed.index(late))
            ordered.insert(pos, it)
            it["moved"] = "waits for " + " and ".join(needs) + ": the commitment is sized on what is left after them"
            placed = [x["id"] for x in ordered]
    for n, i in enumerate(ordered, 1):
        i["rank"] = n
    return ordered


def facts(ranked: list[dict]) -> list[dict]:
    bud = an.budgets()
    frozen = [b["tenant"] for b in bud if b["status"] == "frozen"]
    up = an.upgrades()
    out = []
    for i in ranked[:3]:
        parts = []
        if i["usd"]:
            parts.append(f"saves {i['usd']} USD per month")
        if i["reliability"]:
            parts.append(f"{i['reliability']} reliability points")
        if i["security"]:
            parts.append(f"{i['security']} security points")
        out.append(f"#{i['rank']} {i['title']}: {', '.join(parts) or 'no direct dollar or risk score'}, {i['weeks']} weeks; {i['detail']}")
    out.append(f"{len(frozen)} tenants have exhausted their 30-day error budget: {', '.join(frozen)}")
    out.append(f"{len(up['urgent'])} clusters are within 60 days of end of standard support: {', '.join(up['urgent'])}")
    return [{"id": f"F{n}", "text": t} for n, t in enumerate(out, 1)]


def template(ranked: list[dict], fs: list[dict]) -> str:
    a, b, c = ranked[0], ranked[1], ranked[2]
    return (f"Start with {a['short']} [F1]. Then {b['short']} [F2], and {c['short']} [F3]. "
            f"Changes to clusters that hold a tenant with no error budget left wait for recovery [F4].")


def document(weights: tuple[float, float, float], rationale: str | None = None) -> dict:
    ranked = rank(weights)
    fs = facts(ranked)
    up = an.upgrades()
    c = an.cost()
    return {
        "title": "Platform investment order for the next two quarters",
        "context": f"{len(fl.CLUSTERS)} clusters in {len({c['region'] for c in fl.CLUSTERS.values()})} regions, {len(fl.TENANTS)} tenants, "
                   f"{c['total_usd']} USD per month of compute.",
        "options": [{"rank": i["rank"], "title": i["title"], "usd": i["usd"], "reliability": i["reliability"], "security": i["security"],
                     "weeks": i["weeks"], "score": i["score"], "moved": i.get("moved", "")} for i in ranked],
        "facts": fs, "rationale": rationale if rationale is not None else template(ranked, fs),
        "risks": [w["reason"] for w in up["waves"] if w["gate"] == "hold"] + ["spot capacity can be reclaimed: only tier 2-3 stateless tenants move"],
        "rollout": [f"wave {w['wave']}: {w['cluster']} {w['from']} +{w['steps']} ({w['gate']})" for w in up["waves"]],
        "total_usd": round(math.fsum(i["usd"] for i in ranked)),
    }
