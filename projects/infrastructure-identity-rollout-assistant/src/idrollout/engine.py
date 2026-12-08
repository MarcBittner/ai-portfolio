"""One review of one customer: plan, generated configuration, validation, and diagnosis of the deployed one."""

from __future__ import annotations

from .diagnose import diagnose, diff, fix_all
from .plan import build_plan, dump, generate, parse_inventory
from .validate import validate


def review(text: str) -> dict:
    inv = parse_inventory(text)
    plan = build_plan(inv)
    gen = generate(inv)
    gen_report = validate(gen, inv)
    out = {"customer": inv.name, "plan": plan,
           "generated": {"yaml": dump(gen), "ready": gen_report.passed, **gen_report.as_dict()},
           "deployed": None}
    if inv.deployed is not None:
        rep = validate(inv.deployed, inv)
        diagnoses = diagnose(inv.deployed, inv, rep)
        dep = {"yaml": dump(inv.deployed), **rep.as_dict(), "diagnoses": diagnoses, "no_action": rep.passed,
               "diff": [], "after_fix": None}
        if diagnoses:
            fixed, after = fix_all(inv.deployed, inv, diagnoses)
            dep["diff"] = diff(inv.deployed, fixed)
            dep["after_fix"] = {"passed": after.passed, "samples_passed": sum(r["pass"] for r in after.replay),
                                "samples_total": len(after.replay), "issues": [i["code"] for i in after.issues]}
        out["deployed"] = dep
    return out
