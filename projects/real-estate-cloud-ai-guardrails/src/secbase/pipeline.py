"""Environment bring-up as a pipeline run: validate, policy tests, plan, canary apply, verify, apply rest, with rollback to the previous state version.

Stage timings are not simulated: the page shows what each stage checked and found."""

from __future__ import annotations

from . import policytests, remediate, rules
from .site import PIPELINE_CELLS, State, build, count_by_type, total_properties

STAGES = ("validate", "policy-tests", "plan", "canary-apply", "verify", "apply-rest")

SCENARIOS = {
    "clean": {"title": "Bring up staging-b with module 2.4.0", "version": "2.4.0", "expect": "promoted", "guided": True,
              "story": "The module that carries the fixes from the baseline review. Every check passes and the whole environment is created by one run."},
    "bad-module": {"title": "Module 2.5.0: a refactor opens the admin group to 0.0.0.0/0", "version": "2.5.0", "expect": "blocked:policy-tests", "guided": True,
                   "story": "A default changes in a refactor. The policy tests fail on the plan, before anything exists."},
    "provider-surprise": {"title": "Module 2.4.1: a provider default makes the resident database public at apply time", "version": "2.4.1", "expect": "rolled_back:verify", "guided": True,
                          "story": "Static checks cannot see this. The post-apply verification on the first cell catches it and the run rolls back to the previous version."},
}


def _injected(planned: State, scenario: str) -> State:
    if scenario != "provider-surprise":
        return planned
    return remediate.apply(planned, [{"op": "set", "id": "rds_instance.analytics_db", "path": "publicly_accessible", "value": True}])


def _validate(s: State) -> list[str]:
    errors = []
    for rid, r in s.items():
        for ref in (r.get("kms_key"), *r.get("data_events", []), *(st["resource"] for st in r.get("statements", []))):
            if isinstance(ref, str) and "." in ref and ref not in s and ref != "*":
                errors.append(f"{rid} references {ref}, which does not exist")
    return errors


def run(name: str) -> dict:
    sc = SCENARIOS[name]
    planned = build("staging-b", sc["version"], PIPELINE_CELLS)
    stages: list[dict] = []
    outcome = None

    def stage(st: str, status: str, detail: str, findings: list[dict] | None = None, extra: dict | None = None) -> None:
        stages.append({"stage": st, "status": status, "detail": detail, "findings": [{"id": f["id"], "severity": f["severity"], "evidence": f["evidence"]} for f in findings or []], **(extra or {})})

    errs = _validate(planned)
    stage("validate", "fail" if errs else "pass", "; ".join(errs) if errs else f"{len(planned)} resources, every reference resolves")
    if errs:
        outcome = "blocked:validate"
    if not outcome:
        found = rules.evaluate(planned)
        tests = policytests.run()
        bad = [f for f in found if f["severity"] in ("critical", "high")]
        ok = not bad and tests["failed"] == 0
        stage("policy-tests", "pass" if ok else "fail", f"{len(rules.RULES)} rules over the planned state: {len(found)} findings; policy fixture suite {tests['passed']}/{tests['total']} passed", found)
        if not ok:
            outcome = "blocked:policy-tests"
    if not outcome:
        by = count_by_type(planned)
        stage("plan", "pass", f"Plan: {len(planned)} to add, 0 to change, 0 to destroy; {total_properties(planned)} properties in {by['app_cell']} cells", extra={"by_type": by})
        cell1 = {k: v for k, v in planned.items() if v["type"] != "app_cell" or v["name"] == "cell_c"}
        stage("canary-apply", "pass", f"Applied the shared network, data and identity resources plus cell-c: {len(cell1)} resources, {planned['app_cell.cell_c']['properties']} properties. Previous state version kept for rollback.")
        live = _injected(planned, name)
        found = rules.evaluate({k: v for k, v in live.items() if k in cell1 or v["type"] != "app_cell"})
        bad = [f for f in found if f["severity"] in ("critical", "high")]
        stage("verify", "fail" if bad else "pass", f"Policy rules re-run on what is actually deployed: {len(bad)} critical or high findings", found)
        if bad:
            outcome = "rolled_back:verify"
            stages.append({"stage": "rollback", "status": "done", "detail": f"Restored the previous state version: {len(cell1)} resources removed, 0 left. Blast radius was one cell ({planned['app_cell.cell_c']['properties']} properties) out of {total_properties(planned)}.", "findings": []})
    if not outcome:
        stage("apply-rest", "pass", f"Applied the remaining {len(planned) - len(cell1)} resources")
        outcome = "promoted"
    seen = {s["stage"] for s in stages}
    for st in STAGES:
        if st not in seen:
            stages.append({"stage": st, "status": "skipped", "detail": "not reached", "findings": []})
    stages.sort(key=lambda s: (STAGES.index(s["stage"]) if s["stage"] in STAGES else 99))
    return {"id": name, "title": sc["title"], "story": sc["story"], "module_version": sc["version"], "site": "staging-b", "outcome": outcome, "expected": sc["expect"],
            "blast_properties": planned["app_cell.cell_c"]["properties"] if outcome.startswith("rolled") else 0, "stages": stages, "created": len(planned) if outcome == "promoted" else 0}
