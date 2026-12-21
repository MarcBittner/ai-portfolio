"""One golden pipeline for every service; a stage that fails stops the ones after it."""

from __future__ import annotations

from . import rules, samples

STAGES = ["lint", "unit tests", "terraform plan", "policy checks", "canary deploy", "verify SLO", "promote"]


def run(commit: str) -> dict:
    """`commit` picks a canned scenario; this is a model of the stages, not a CI server."""
    scenarios = {"ok": ("new_service", None), "bad_infra": ("shortcut_db", None), "bad_canary": ("new_service", "canary"), "bad_tests": ("new_service", "tests")}
    if commit not in scenarios:
        raise KeyError(commit)
    sample, fail = scenarios[commit]
    plan = samples.plan_for(sample)
    review = rules.review(plan)
    results, stop = [], None
    for stage in STAGES:
        if stop:
            results.append({"stage": stage, "status": "skipped", "detail": ""})
            continue
        status, detail = "passed", ""
        if stage == "unit tests" and fail == "tests":
            status, detail = "failed", "test_refund_rounding failed"
        elif stage == "policy checks" and review["findings"]:
            status, detail = "failed", "; ".join(f"{f['rule']} {f['address']}" for f in review["findings"])
        elif stage == "canary deploy":
            detail = "5% of traffic for 10 minutes"
        elif stage == "verify SLO" and fail == "canary":
            status, detail = "failed", "5xx ratio 3.1% on the canary, budget burn 31x: rolled back automatically"
        elif stage == "terraform plan":
            detail = f"{review['resources']} resources, state locked per service"
        results.append({"stage": stage, "status": status, "detail": detail})
        if status == "failed":
            stop = stage
    return {"commit": commit, "stages": results, "outcome": "promoted" if not stop else f"stopped at {stop}"}
