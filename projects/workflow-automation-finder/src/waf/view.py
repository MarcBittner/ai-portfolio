"""Fold an agent trace into the view the UI renders. Readiness is computed here, from the
validator's result only."""

from waf.planner import _summary


def build_view(customer: str | None, steps: list[dict]) -> dict:
    got = {}
    for s in steps:
        if s["ok"] and s["result"]:
            got[s["tool"]] = s["result"]
    view: dict = {"customer": customer}
    if "find_automation_candidates" in got:
        view["candidates"] = got["find_automation_candidates"]["candidates"]
        view["request"] = got["find_automation_candidates"]["request"]
    if "list_risks" in got:
        view["risks"] = got["list_risks"]["risks"]
    if "build_integration" in got:
        view["artifact"] = dict(got["build_integration"]["artifact"])
    validation = got.get("validate_integration")
    diagnosis = got.get("diagnose_failure")
    if validation:
        view["validation"] = validation
    if diagnosis:
        view["diagnosis"] = {k: v for k, v in diagnosis.items() if k != "config"}
        view["fixed_config"] = diagnosis["config"] if diagnosis["fixed"] else None
    if "artifact" in view:
        ready = bool(validation and validation["passed"])
        if diagnosis and diagnosis["fixed"] and not ready:
            ready = True
            view["artifact"]["config"] = diagnosis["config"]
            view["artifact"]["status_note"] = "ready after the diagnosed patch"
        view["artifact"]["status"] = "ready" if ready else (
            "blocked" if validation else "draft")
    if "measure_payoff" in got:
        view["payoff"] = got["measure_payoff"]
    view["facts"] = _summary([(s["tool"], s["result"]) for s in steps if s["ok"]],
                             customer or "")
    return view
