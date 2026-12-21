import math

from .data import BUDGET_K, GATE_LABELS, LITERACY, PILOTS, QUARTER_CAPACITY, REGULATED, TOOLS

HARD_GATES = ("owner", "metric_defined", "data_classified")


def progress(p):
    if p["actual"] is None or p["target"] == p["baseline"]:
        return None
    return round((p["actual"] - p["baseline"]) / (p["target"] - p["baseline"]), 2)


def gate_result(p):
    missing = [GATE_LABELS[g] for g, ok in p["gates"].items() if not ok]
    hard = [GATE_LABELS[g] for g in HARD_GATES if not p["gates"][g]]
    if hard:
        verdict = "Needs data"
    elif missing:
        verdict = "Conditional"
    else:
        verdict = "Cleared"
    return {"verdict": verdict, "missing": missing}


def stage_decision(p):
    g = gate_result(p)
    pr = progress(p)
    if p["stage"] == "idea":
        nxt = "Start pilot" if g["verdict"] == "Cleared" else "Close the gaps first"
    elif p["stage"] == "pilot":
        if g["verdict"] == "Needs data":
            nxt = "Pause pilot"
        elif pr is not None and pr >= 0.8:
            nxt = "Move to production"
        elif pr is not None and pr >= 0.4:
            nxt = "Keep piloting"
        else:
            nxt = "Stop or redesign"
    else:
        nxt = "Scale" if pr is not None and pr >= 1.0 else "Fix before scaling"
    return {"next": nxt, "progress": pr, **g}


def score(p):
    return round((p["value_k"] - p["cost_k"]) / p["effort"], 1)


def build_roadmap(pilots=None, budget_k=BUDGET_K):
    pilots = PILOTS if pilots is None else pilots
    rows = []
    for p in pilots:
        d = stage_decision(p)
        rows.append({**{k: p[k] for k in ("id", "dept", "name", "stage", "value_k", "cost_k", "effort", "metric")}, **d, "score": score(p)})
    live = [r for r in rows if r["stage"] != "production" and r["next"] not in ("Pause pilot", "Stop or redesign")]
    live.sort(key=lambda r: (r["verdict"] != "Cleared", -r["score"]))
    spent = 0
    plan, deferred = [], []
    for r in live:
        if r["verdict"] == "Needs data":
            deferred.append({**r, "why": "Blocked on: " + ", ".join(r["missing"])})
        elif spent + r["cost_k"] > budget_k:
            deferred.append({**r, "why": "Over the budget"})
        else:
            spent += r["cost_k"]
            plan.append(r)
    for i, r in enumerate(plan):
        r["quarter"] = f"Q{i // QUARTER_CAPACITY + 1}"
    held = [r for r in rows if r not in live and r["stage"] != "production"]
    for r in held:
        deferred.append({**r, "why": "Stopped by the stage rule: " + r["next"]})
    return {"budget_k": budget_k, "spent_k": spent, "plan": plan, "deferred": deferred,
            "production": [r for r in rows if r["stage"] == "production"], "all": rows}


def metrics_rollup(pilots=None):
    pilots = PILOTS if pilots is None else pilots
    measured = [(p, progress(p)) for p in pilots if progress(p) is not None]
    value_in_prod = sum(p["value_k"] for p in pilots if p["stage"] == "production")
    return {
        "pilots": len(pilots),
        "measured": len(measured),
        "avg_progress": round(math.fsum(v for _, v in measured) / len(measured), 2) if measured else None,
        "value_in_production_k": value_in_prod,
        "value_pipeline_k": sum(p["value_k"] for p in pilots if p["stage"] != "production"),
        "without_metric": [p["name"] for p in pilots if not p["metric"]],
    }


def enablement(pilots=None):
    pilots = PILOTS if pilots is None else pilots
    out = []
    for dept, info in LITERACY.items():
        n = sum(1 for p in pilots if p["dept"] == dept and p["stage"] != "idea")
        ideas = sum(1 for p in pilots if p["dept"] == dept and p["stage"] == "idea")
        gap = max(0, 3 - info["level"])
        priority = "Now" if gap and (n or ideas) else "Next" if info["level"] < 4 else "Peer coach"
        out.append({"dept": dept, "level": info["level"], "people": info["people"], "needs": info["needs"], "live_pilots": n, "priority": priority})
    order = {"Now": 0, "Next": 1, "Peer coach": 2}
    return sorted(out, key=lambda r: (order[r["priority"]], -r["people"]))


def what_if(pilot_id, fixes, budget_k=BUDGET_K):
    sample = [{**p, "gates": dict(p["gates"])} for p in PILOTS]
    for p in sample:
        if p["id"] == pilot_id:
            for g in fixes:
                if g in p["gates"]:
                    p["gates"][g] = True
    return build_roadmap(sample, budget_k)


def governance(pilots=None):
    pilots = PILOTS if pilots is None else pilots
    out = []
    for p in pilots:
        high = p["id"] in REGULATED
        approvers = ["Department owner"] + (["Security", "Legal and privacy"] if high else [])
        out.append({"id": p["id"], "dept": p["dept"], "name": p["name"], "tier": "High" if high else "Standard",
                    "approvers": approvers, "ready": gate_result(p)["verdict"] == "Cleared"})
    return out


def consolidate(tools=None, retire_below=0.65):
    tools = TOOLS if tools is None else tools
    groups = {}
    for t in tools:
        groups.setdefault(t["category"], []).append(t)
    out, saved = [], 0
    for cat, ts in groups.items():
        keep = max(ts, key=lambda t: (t["efficacy"], -t["cost_k"]))
        rows = []
        for t in ts:
            if t is keep:
                action = "Keep as the shared tool" if len(ts) > 1 else "Keep"
            elif t["efficacy"] < retire_below:
                action = "Retire and move seats to " + keep["name"]
                saved += t["cost_k"]
            else:
                action = "Move seats to " + keep["name"] + " at renewal"
                saved += t["cost_k"]
            rows.append({**t, "cost_per_seat": round(t["cost_k"] * 1000 / t["seats"]), "action": action})
        out.append({"category": cat, "tools": rows, "overlap": len(ts) > 1})
    total = sum(t["cost_k"] for t in tools)
    return {"groups": out, "total_k": total, "gross_saving_k": saved, "note": "Gross: before the shared tool's added seats are priced."}
