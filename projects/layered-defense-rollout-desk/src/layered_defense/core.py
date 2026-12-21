from __future__ import annotations

import copy
from typing import Any

from .data import CAPABILITIES, LAYERS, REGION_REGIME, SENSITIVITY, STACKS

LAYER_WEIGHT = {"network": 1.0, "endpoint": 1.0, "identity": 1.3, "application": 1.2, "data": 1.4, "cloud": 1.0}
STATUS = {0: "none", 1: "partial", 2: "in place"}
CAP = {c["id"]: c for c in CAPABILITIES}
STACK = {s["id"]: s for s in STACKS}


def method_for(cap_id: str, stack: dict) -> dict | None:
    have = set(stack["features"]) | ({"can_tokenize"} if stack["can_tokenize"] else set())
    for m in CAP[cap_id]["methods"]:
        if set(m["needs"]) <= have:
            return m
    return None


def apply_all(applied: list[dict]) -> list[dict]:
    stacks = copy.deepcopy(STACKS)
    by_id = {s["id"]: s for s in stacks}
    for a in applied:
        s, c = by_id.get(a.get("stack")), CAP.get(a.get("cap"))
        if s is None or c is None or method_for(c["id"], s) is None:
            continue
        s["level"][c["layer"]] = 2
        if c["id"] == "data-protection" and method_for(c["id"], s)["how"].startswith("tokenize"):
            s["pan"]["stores"] = False
    return stacks


def sensitivity(s: dict) -> int:
    return max(SENSITIVITY[d] for d in s["data"])


def region_factor(s: dict) -> float:
    return 1 + 0.15 * (len(s["regions"]) - 1)


def gaps(stacks: list[dict]) -> list[dict]:
    out = []
    for s in stacks:
        for layer in LAYERS:
            lvl = s["level"][layer]
            if lvl == 2:
                continue
            risk = round(sensitivity(s) * LAYER_WEIGHT[layer] * region_factor(s) * (2 - lvl) / 2 * 4, 1)
            cap = next(c for c in CAPABILITIES if c["layer"] == layer)
            m = method_for(cap["id"], s)
            out.append({"stack": s["id"], "stack_name": s["name"], "layer": layer, "status": STATUS[lvl],
                        "risk": risk, "cap": cap["id"], "cap_name": cap["name"],
                        "method": m["how"] if m else None, "days": m["days"] if m else None})
    return sorted(out, key=lambda g: (-g["risk"], g["stack"], g["layer"]))


def coverage(stacks: list[dict]) -> dict[str, Any]:
    total = len(stacks) * len(LAYERS) * 2
    got = sum(s["level"][layer] for s in stacks for layer in LAYERS)
    by_layer = {layer: round(100 * sum(s["level"][layer] for s in stacks) / (len(stacks) * 2)) for layer in LAYERS}
    return {"pct": round(100 * got / total), "by_layer": by_layer}


def pci_scope(stacks: list[dict]) -> dict[str, Any]:
    cde = [s for s in stacks if any(s["pan"].values())]
    ids = {s["id"] for s in cde}
    rows = []
    for s in stacks:
        if s["id"] in ids:
            why = [k for k, v in s["pan"].items() if v]
            rows.append({"stack": s["id"], "name": s["name"], "scope": "in scope", "why": "PAN " + ", ".join(why)})
        elif s["level"]["network"] < 2 and any(x in s["data"] for x in ("payments", "financial")) and cde:
            rows.append({"stack": s["id"], "name": s["name"], "scope": "connected-to",
                         "why": "shares a flat network with card systems"})
        else:
            rows.append({"stack": s["id"], "name": s["name"], "scope": "out of scope", "why": "no PAN, segmented"})
    n = {k: sum(1 for r in rows if r["scope"] == k) for k in ("in scope", "connected-to", "out of scope")}
    return {"rows": rows, "counts": n}


def state(applied: list[dict]) -> dict[str, Any]:
    stacks = apply_all(applied)
    g = gaps(stacks)
    base = coverage(apply_all([]))["pct"]
    cov = coverage(stacks)
    days = sum(x["days"] for x in g if x["days"] and x["risk"] >= 12)
    return {
        "layers": LAYERS,
        "stacks": [{"id": s["id"], "name": s["name"], "tech": s["tech"], "year": s["year"],
                    "regions": s["regions"], "data": s["data"], "level": s["level"]} for s in stacks],
        "gaps": g, "coverage": cov, "baseline_pct": base, "pci": pci_scope(stacks),
        "open_unreachable": [x["stack"] + "/" + x["layer"] for x in g if x["method"] is None],
        "high_risk_days": days,
    }


def rollout(cap_id: str) -> list[dict]:
    """Per-stack plan for one capability, fastest route first, skipping stacks already covered."""
    c = CAP[cap_id]
    plan = []
    for s in STACKS:
        if s["level"][c["layer"]] == 2:
            plan.append({"stack": s["id"], "name": s["name"], "state": "already in place"})
            continue
        m = method_for(cap_id, s)
        plan.append({"stack": s["id"], "name": s["name"], "state": "ready" if m else "needs a wrapper",
                     "method": m["how"] if m else "no supported hook; front it with a proxy or retire it",
                     "days": m["days"] if m else None, "tech": s["tech"], "year": s["year"]})
    return plan


def brief(applied: list[dict]) -> dict[str, Any]:
    st = state(applied)
    top = st["gaps"][:3]
    regimes = sorted({r for s in apply_all(applied) for r in s["regions"]})
    exposed = {}
    for s in apply_all(applied):
        for r in s["regions"]:
            exposed[r] = exposed.get(r, 0) + sum(1 for layer in LAYERS if s["level"][layer] < 2)
    lines = [
        f"Layer coverage is {st['coverage']['pct']}% (baseline {st['baseline_pct']}%).",
        f"Card-data scope: {st['pci']['counts']['in scope']} systems in scope, "
        f"{st['pci']['counts']['connected-to']} connected-to, {st['pci']['counts']['out of scope']} out.",
        "Top open risks: " + "; ".join(f"{g['stack_name']} {g['layer']} ({g['risk']})" for g in top) + ".",
    ]
    for r in regimes:
        lines.append(f"{r}: {exposed[r]} open layer gaps. Governing regime: {REGION_REGIME[r]}.")
    return {"lines": lines, "worst": top}
