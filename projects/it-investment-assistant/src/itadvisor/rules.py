"""A small forward-chaining expert system. Derived facts feed later rules, and each recommendation carries the
rules that fired for it. No model is involved in any verdict."""

from __future__ import annotations

from datetime import date

from . import embed
from .data import OBJECTIVES, TODAY
from .graph import Graph

SOON_DAYS = 365
ACTIONS = ["replace", "invest", "consolidate", "retire", "keep"]


def doc(g: Graph, x: str) -> str:
    a = g.assets[x]
    return f"{a.name}: {a.description}"


def infer(g: Graph, today: str = TODAY) -> dict[str, dict]:
    now = date.fromisoformat(today)
    facts: dict[str, dict] = {x: {"objectives": set(), "fired": []} for x in g.assets}

    def fire(x: str, rule: str, why: str) -> None:
        facts[x][rule] = True
        facts[x]["fired"].append({"rule": rule, "why": why})

    for x, a in g.assets.items():
        if a.objective:
            facts[x]["objectives"].add(a.objective)
    changed = True
    while changed:  # an objective flows down to everything its systems stand on
        changed = False
        for consumer, provider in g.edges:
            new = facts[consumer]["objectives"] - facts[provider]["objectives"]
            if new:
                facts[provider]["objectives"] |= new
                changed = True

    for x, a in g.assets.items():
        f = facts[x]
        if f["objectives"] and not a.objective:
            fire(x, "carries-objective", "underpins " + ", ".join(OBJECTIVES.get(o, o) for o in sorted(f["objectives"])))
        days = (a.support_ends - now).days
        if days < 0:
            fire(x, "out-of-support", f"support ended {a.support_ends}")
        elif days <= SOON_DAYS:
            fire(x, "support-ending", f"support ends {a.support_ends}, {days} days away")
        n = len(g.impact(x))
        if n >= 3:
            fire(x, "wide-blast-radius", f"{n} systems stop working without it")
    _, overlap = embed.thresholds()
    for x, a in g.assets.items():
        for y, b in g.assets.items():
            cheaper = x != y and a.kind == b.kind == "application" and (a.annual_cost, x) < (b.annual_cost, y)
            if cheaper and embed.similarity(a.description, b.description) >= overlap:
                fire(x, "overlaps", f"does much the same job as {b.name}")
                facts[x]["merge_into"] = y
    for x in g.assets:
        if not g.impact(x) and not facts[x]["objectives"]:
            fire(x, "no-consumers", "nothing depends on it and it serves no stated objective")
    return facts


def recommend(g: Graph, today: str = TODAY) -> list[dict]:
    facts = infer(g, today)
    out = []
    for x, a in g.assets.items():
        f = facts[x]
        ageing = f.get("out-of-support") or f.get("support-ending")
        if f.get("overlaps"):
            action, because = "consolidate", f"move its users to {f['merge_into']} and drop {a.annual_cost:,} USD a year"
        elif f.get("no-consumers"):
            action, because = "retire", f"saves {a.annual_cost:,} USD a year"
        elif ageing and (f["objectives"] or g.impact(x)):
            action, because = "replace", "upgrade or replace before it takes dependent work down"
        elif f.get("wide-blast-radius"):
            action, because = "invest", "add redundancy: many systems stand on it"
        else:
            action, because = "keep", "no rule calls for change"
        impacted = len(g.impact(x))
        risk = (3 if f.get("out-of-support") else 2 if f.get("support-ending") else 1 if f.get("wide-blast-radius") else 0)
        score = risk * (1 + impacted) * (1 + len(f["objectives"]))
        out.append({"id": x, "name": a.name, "action": action, "because": because, "score": score,
                    "annual_cost": a.annual_cost, "change_cost": a.change_cost, "objectives": sorted(f["objectives"]),
                    "fired": f["fired"]})
    return sorted(out, key=lambda r: (-r["score"], ACTIONS.index(r["action"]), r["id"]))


def fund(recs: list[dict], budget: int) -> dict:
    """Greedy pick of replace and invest work by risk score per dollar within the budget."""
    chosen, spent = [], 0
    pool = [r for r in recs if r["action"] in ("replace", "invest") and r["score"]]
    for r in sorted(pool, key=lambda r: (-r["score"] / max(r["change_cost"], 1), r["id"])):
        if spent + r["change_cost"] <= budget:
            chosen.append(r["id"])
            spent += r["change_cost"]
    total = sum(r["score"] for r in pool)
    covered = sum(r["score"] for r in pool if r["id"] in chosen)
    deferred = sorted(r["id"] for r in pool if r["id"] not in chosen)
    return {"budget": budget, "spent": spent, "chosen": chosen, "deferred": deferred,
            "risk_covered_pct": round(100 * covered / total) if total else 0}
