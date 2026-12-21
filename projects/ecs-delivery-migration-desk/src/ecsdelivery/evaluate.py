"""Seeded evals with answer keys: stack reviews, pipeline audits, migration rollbacks and task-definition secrets."""

from __future__ import annotations

import json

from . import llm, migration, pipeline, stack

STACK_CASES = [
    ("dev-add-worker", "pass", []),
    ("staging-scale-capacity", "needs_review", ["cost-jump", "protection-off", "log-retention"]),
    ("prod-rds-upgrade", "block", ["stateful-destroy", "open-ingress", "iam-wildcard", "public-bucket"]),
    ("prod-ci-oidc-role", "block", ["long-lived-credential", "oidc-subject-wildcard", "hardcoded-secret", "log-retention"]),
]

PIPELINE_CASES = [
    ("oidc-digest-release", "pass", []),
    ("static-keys-latest", "block", ["static-keys", "oidc-missing", "mutable-tag", "no-auto-rollback", "no-environment"]),
    ("shared-role-tag-promote", "block", ["shared-deploy-role", "mutable-tag"]),
    ("prod-without-gates", "block", ["no-auto-rollback", "prod-unapproved"]),
]


def run() -> dict:
    cases: list[dict] = []
    for plan_id, verdict, rules in STACK_CASES:
        r = stack.review(plan_id)
        got = {f["rule"] for f in r["findings"]}
        ok = r["verdict"] == verdict and set(rules) <= got
        cases.append({"kind": "stack", "id": plan_id, "ok": ok, "expected": verdict, "got": r["verdict"], "missing_rules": sorted(set(rules) - got)})
    for wf_id, verdict, rules in PIPELINE_CASES:
        a = pipeline.audit(wf_id)
        got = {f["rule"] for f in a["findings"]}
        ok = a["verdict"] == verdict and set(rules) <= got
        cases.append({"kind": "pipeline", "id": wf_id, "ok": ok, "expected": verdict, "got": a["verdict"], "missing_rules": sorted(set(rules) - got)})
    for dep_id, dep in migration.DEPLOYS.items():
        sim = migration.run(dep_id)
        want_outcome, want_rev = dep["expect"]
        ok = sim["outcome"] == want_outcome and sim["active_revision"] == want_rev
        rollback_ok = bool(sim["rollback_command"]) and sim["rollback_seconds"] == migration.ROLLBACK_MIN * 60
        ok = ok and (rollback_ok if want_outcome == "rolled_back" else sim["rollback_command"] is None)
        cases.append({"kind": "migration", "id": dep_id, "ok": ok, "expected": f"{want_outcome} rev {want_rev}", "got": f"{sim['outcome']} rev {sim['active_revision']}"})
    for legacy in migration.LEGACY:
        td = migration.task_definition(legacy)
        text = json.dumps(td)
        secret_names = set(migration.LEGACY[legacy]["secrets"])
        secrets = td["containerDefinitions"][0].get("secrets", [])
        ok = {s["name"] for s in secrets} == secret_names and all("valueFrom" in s and "value" not in s for s in secrets) and "@sha256:" in td["containerDefinitions"][0]["image"]
        ok = ok and all(name not in text.replace(f'"{name}"', "") for name in secret_names)
        cases.append({"kind": "taskdef", "id": legacy, "ok": ok, "expected": "secret references only, digest image", "got": "ok" if ok else "plaintext or mutable image"})
    generated = pipeline.generate("claims-api")
    # generated workflow must satisfy the same rules as the good sample
    pipeline.WORKFLOWS["_generated"] = {"title": "generated", "files": generated["files"], "expect": {}}
    try:
        audit = pipeline.audit("_generated")
    finally:
        pipeline.WORKFLOWS.pop("_generated", None)
    cases.append({"kind": "generator", "id": "claims-api", "ok": audit["verdict"] == "pass", "expected": "pass", "got": audit["verdict"]})
    facts, _ = llm.stack_facts(stack.review("prod-rds-upgrade"))
    cases.append({"kind": "grounding", "id": "rejects-fabricated-number", "ok": not llm.grounded("This changes 99 things.", facts), "expected": "rejected", "got": "rejected"})
    passed = sum(1 for c in cases if c["ok"])
    return {"passed": passed == len(cases), "passed_count": passed, "total": len(cases), "cases": cases, "summary": f"{passed}/{len(cases)} checks passed"}
