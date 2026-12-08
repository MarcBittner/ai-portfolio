"""Session view over the account: applied changes replay deterministically onto the seeded state."""

from __future__ import annotations

from functools import lru_cache

from . import fixes, rules
from .aws import OLD_MODULE, State, account, drift


@lru_cache(maxsize=256)
def state_for(applied: tuple) -> tuple[State, State]:
    desired, actual = account()
    for fid, opt_id in applied:
        f = next((x for x in rules.evaluate(actual) if x["id"] == fid), None)
        opt = next((o for o in fixes.options(desired, actual, f) if o["id"] == opt_id), None) if f else None
        if opt:
            actual = fixes.apply(actual, opt["ops"])
            if opt["kind"] == "module-change":
                desired = fixes.apply(desired, opt["ops"])
    return desired, actual


def origin(f: dict, desired: State, actual: State) -> str:
    return "drift" if f["resource"] in {d["resource"] for d in drift(desired, actual)} else "module"


@lru_cache(maxsize=256)
def analyze(applied: tuple) -> dict:
    desired, actual = state_for(applied)
    findings = [{**f, "origin": origin(f, desired, actual)} for f in rules.evaluate(actual)]
    flagged = {f["resource"] for f in findings}
    drift_items = [{**d, "security_relevant": d["resource"] in flagged} for d in drift(desired, actual)]
    sev: dict[str, int] = {}
    ctl: dict[str, int] = {}
    regions: dict[str, dict] = {}
    for r in actual.values():
        g = regions.setdefault(r.get("region", "global"), {"resources": 0, "findings": 0, "worst": None})
        g["resources"] += 1
    for f in findings:
        g = regions[f["region"]]
        g["findings"] += 1
        g["worst"] = f["severity"] if g["worst"] is None or rules.ORDER[f["severity"]] < rules.ORDER[g["worst"]] else g["worst"]
    for f in findings:
        sev[f["severity"]] = sev.get(f["severity"], 0) + 1
        for c in f["controls"]:
            ctl[c] = ctl.get(c, 0) + 1
    return {"findings": findings, "drift": drift_items, "severity": sev, "controls": dict(sorted(ctl.items())), "regions": dict(sorted(regions.items())), "sla_days": rules.SLA_DAYS, "resources": len(actual), "module_version": OLD_MODULE, "applied": len(applied)}


def finding_detail(applied: tuple, fid: str) -> dict | None:
    desired, actual = state_for(applied)
    f = next((x for x in analyze(applied)["findings"] if x["id"] == fid), None)
    if f is None:
        return None
    an = fixes.analyse(desired, actual, f)
    opts = an["options"]
    rec = next((o for o in opts if o["id"] == an["recommended"]), None)
    trace = [
        {"tool": "inspect_resource", "args": f["resource"], "result": f"{len(f['evidence'])} evidence fields: " + ", ".join(f["evidence"])},
        {"tool": "compare_with_desired", "args": f["resource"], "result": "changed outside the code" if f["origin"] == "drift" else "matches the module output; the defect is in the module"},
        *[{"tool": "simulate_option", "args": o["id"], "result": f"{'clears' if o['cleared'] else 'does not clear'} the finding, {len(o['introduced'])} new findings, {o['blast']['services_disrupted']} services disrupted, gate {'passes' if o['gate']['allowed'] else 'blocks'}"} for o in opts],
        {"tool": "choose", "args": "", "result": f"recommend {an['recommended']}" if rec else "no option passes: escalate to a human"},
    ]
    return {"finding": f, "options": opts, "recommended": an["recommended"], "trace": trace, "pr": fixes.pr_draft(f, rec, f["origin"]) if rec else None}
