"""Session view over the estate: applied changes replay deterministically onto the seeded state."""

from __future__ import annotations

from functools import lru_cache

from . import remediate, rules
from .site import State, drift, prod_us


@lru_cache(maxsize=256)
def state_for(applied: tuple) -> tuple[State, State]:
    desired, actual = prod_us()
    for fid, opt_id in applied:
        f = next((x for x in rules.evaluate(actual) if x["id"] == fid), None)
        opt = next((o for o in remediate.options(desired, actual, f) if o["id"] == opt_id), None) if f else None
        if opt:
            actual = remediate.apply(actual, opt["ops"])
            if opt["kind"] == "module-change":
                desired = remediate.apply(desired, opt["ops"])
    return desired, actual


def origin(f: dict, desired: State, actual: State) -> str:
    return "drift" if f["resource"] in {d["resource"] for d in drift(desired, actual)} else "module"


@lru_cache(maxsize=256)
def analyze(applied: tuple) -> dict:
    desired, actual = state_for(applied)
    findings = [{**f, "origin": origin(f, desired, actual)} for f in rules.evaluate(actual)]
    dr = drift(desired, actual)
    flagged = {f["resource"] for f in findings}
    drift_items = [{**d, "security_relevant": d["resource"] in flagged} for d in dr]
    sev: dict[str, int] = {}
    owners: dict[str, int] = {}
    for f in findings:
        sev[f["severity"]] = sev.get(f["severity"], 0) + 1
        owners[f["owner"]] = owners.get(f["owner"], 0) + 1
    failing = {f["family"] for f in findings}
    families = [{"family": fam, "rules": sum(r.family == fam for r in rules.RULES.values()), "findings": sum(f["family"] == fam for f in findings), "status": "fail" if fam in failing else "pass"} for fam in rules.FAMILIES]
    return {"findings": findings, "drift": drift_items, "severity": sev, "owners": dict(sorted(owners.items())), "families": families, "sla_days": rules.SLA_DAYS, "resources": len(actual), "module_version": "2.1.0", "applied": len(applied)}


def finding_detail(applied: tuple, fid: str) -> dict | None:
    desired, actual = state_for(applied)
    f = next((x for x in analyze(applied)["findings"] if x["id"] == fid), None)
    if f is None:
        return None
    an = remediate.analyse(desired, actual, f)
    opts = an["options"]
    rec = next((o for o in opts if o["id"] == an["recommended"]), None)
    trace = [
        {"tool": "inspect_resource", "args": f["resource"], "result": f"{len(f['evidence'])} evidence fields: " + ", ".join(f["evidence"])},
        {"tool": "compare_with_desired", "args": f["resource"], "result": "added or changed outside the code" if f["origin"] == "drift" else "matches the module output; the defect is in the module"},
        *[{"tool": "simulate_option", "args": o["id"], "result": f"{'clears' if o['cleared'] else 'does not clear'} the finding, {len(o['introduced'])} new findings, {o['blast']['properties_disrupted']} properties disrupted, gate {'passes' if o['gate']['allowed'] else 'blocks'}"} for o in opts],
        {"tool": "choose", "args": "", "result": f"recommend {an['recommended']}" if rec else "no option passes: escalate to a human"},
    ]
    pr = remediate.pr_draft(f, rec, f["origin"]) if rec else None
    return {"finding": f, "options": opts, "recommended": an["recommended"], "trace": trace, "pr": pr}
