"""Pull-request gate: the same rules that review the running account check the plan a change would produce."""

from __future__ import annotations

import copy

from . import hcl
from .aws import DISTRICTS, FIXED_MODULE, State, bucket_id, build
from .rules import evaluate


def _new_district() -> State:
    return build(FIXED_MODULE, (*DISTRICTS, "d-elm"))


def _public_export() -> State:
    s = build(FIXED_MODULE)
    s["aws_s3_bucket.exports_oak"] = {"type": "aws_s3_bucket", "name": "exports_oak", "data_class": "student-pii", "district": "d-oak", "encryption": "aes256", "kms_key": None, "versioning": True,
                                       "access_logging": True, "public_access_block": False, "readers": ["d-oak-app"], "tags": {"owner": "data-platform"}}
    return s


def _wildcard_role() -> State:
    s = build(FIXED_MODULE)
    s["aws_iam_role.reporting_job"] = {"type": "aws_iam_role", "name": "reporting_job", "district": None, "break_glass": False, "mfa_required": False,
                                       "statements": [{"effect": "Allow", "actions": ["s3:*"], "resources": ["*"], "district_tag_condition": False}], "tags": {"owner": "data-platform"}}
    return s


def _widen_assistant() -> State:
    s = build(FIXED_MODULE)
    s["aws_iam_role.assistant"]["statements"] = [{"effect": "Allow", "actions": ["s3:GetObject"], "resources": [bucket_id(d) for d in DISTRICTS], "district_tag_condition": False}]
    return s


SCENARIOS = {
    "new-district": {"title": "Onboard a third district with the module", "build": _new_district, "guided": "Clean run: the module output passes every rule."},
    "public-export": {"title": "PR adds a student export bucket", "build": _public_export, "guided": "Blocked: the new bucket is open to the public and not encrypted with the customer key."},
    "wildcard-role": {"title": "PR adds a reporting job role", "build": _wildcard_role, "guided": "Blocked: s3:* on every resource, and it is not a MFA-protected break-glass role."},
    "widen-assistant": {"title": "PR removes the assistant's district condition 'to simplify the policy'", "build": _widen_assistant, "guided": "Blocked: one assistant credential could read every district's records."},
}


def refs_ok(s: State) -> list[str]:
    missing = []
    for rid, r in s.items():
        for key in ("kms_key", "security_group", "role", "log_group"):
            ref = r.get(key)
            if ref and ref not in s:
                missing.append(f"{rid} -> {ref}")
    return missing


def run(name: str) -> dict:
    sc = SCENARIOS[name]
    base = build(FIXED_MODULE)
    plan = sc["build"]()
    added = sorted(set(plan) - set(base))
    changed = sorted(k for k in set(plan) & set(base) if plan[k] != base[k])
    findings = evaluate(plan)
    dangling = refs_ok(plan)
    stages = [
        {"stage": "validate", "status": "fail" if dangling else "pass", "detail": dangling or "every reference resolves", "findings": []},
        {"stage": "policy-check", "status": "fail" if findings else "pass", "detail": f"{len(findings)} findings on the planned state", "findings": [{"id": f["id"], "severity": f["severity"], "title": f["title"], "evidence": f["evidence"]} for f in findings]},
        {"stage": "plan", "status": "pass", "detail": f"Plan: {len(added)} to add, {len(changed)} to change, 0 to destroy.", "findings": []},
    ]
    failed = next((s for s in stages if s["status"] == "fail"), None)
    stages.append({"stage": "merge-and-apply", "status": "skipped" if failed else "pass", "detail": "not run: nothing is created" if failed else f"created {len(added)} resources", "findings": []})
    shown = "".join(hcl.render(plan[k]) for k in added[:3]) or "".join(hcl.render(plan[k]) for k in changed[:2])
    return {"id": name, "title": sc["title"], "outcome": f"blocked:{failed['stage']}" if failed else "promoted", "stages": stages, "created": 0 if failed else len(added), "added": added, "changed": changed,
            "hcl": shown, "guided": sc["guided"], "baseline_findings": len(evaluate(copy.deepcopy(base)))}
