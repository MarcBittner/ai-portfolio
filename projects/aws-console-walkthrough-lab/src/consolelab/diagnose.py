"""Run the checks, plan the fix, apply it step by step to a copy, and assemble the validated training record."""

from __future__ import annotations

import copy
import re

from . import checks, fixes
from .account import Scenario

ID_RE = re.compile(r"\b(?:sg|i|rtb|igw|subnet|vpc|vpce|acl|nat)-[0-9a-f]{8}\b")


def known_ids(a: dict) -> set[str]:
    ids: set[str] = set(a["buckets"]) | set(a["roles"]) | set(a["nacls"]) | set(a["endpoints"]) | set(a["igw"])
    for sec in ("vpcs", "subnets", "route_tables", "security_groups", "instances"):
        ids |= set(a[sec])
    return ids


def _failing(kind: str, a: dict, t: dict) -> list[checks.Check]:
    return [c for c in checks.run(kind, a, t) if not c.ok]


def diagnose(s: Scenario) -> dict:
    all_checks = checks.run(s.kind, s.account, s.task)
    failed = [c for c in all_checks if not c.ok]
    ops: list[fixes.Op] = []
    for c in failed:
        ops += fixes.plan(s.account, s.task, c.cause)
    work = copy.deepcopy(s.account)
    progress = []
    for op in ops:
        op.apply(work)
        progress.append({"after": op.summary, "failing": len(_failing(s.kind, work, s.task))})
    steps = []
    for op in ops:
        for st in op.steps:
            steps.append({**st, "n": len(steps) + 1})
    cause = failed[0].cause if failed else ""
    lesson, avoid = fixes.LESSONS.get(cause, ("", ""))
    rec = {
        "id": s.id, "kind": s.kind, "title": s.title, "symptom": s.symptom,
        "checks": [c.as_dict() for c in all_checks],
        "root_cause": cause or "none",
        "verdict": "no fault found" if not failed else f"{len(failed)} failing check(s); root cause {cause}",
        "steps": steps, "ops": [op.summary for op in ops],
        "cli": "\n".join(op.cli for op in ops), "terraform": "\n\n".join(op.terraform for op in ops),
        "progress": progress, "lesson": lesson, "avoid": avoid,
        "verification": {"before_failing": len(failed), "after_failing": len(_failing(s.kind, work, s.task))},
    }
    rec["problems"] = validate(rec, s.account)
    return rec


def validate(rec: dict, a: dict) -> list[str]:
    """A record is only exported when every step points at a real resource, the order is sound and the fix verified."""
    ids = known_ids(a)
    bad = []
    for st in rec["steps"]:
        if st["resource"] not in ids:
            bad.append(f"step {st['n']} cites unknown resource {st['resource']}")
        for m in ID_RE.findall(" ".join([st["action"], st["value"], *st["path"]])):
            if m not in ids and not m.startswith("vpce-new"):
                bad.append(f"step {st['n']} mentions unknown id {m}")
        if not st["path"] or st["path"][0] not in {"EC2", "S3", "IAM", "VPC"}:
            bad.append(f"step {st['n']} has no console service")
    if [s["n"] for s in rec["steps"]] != list(range(1, len(rec["steps"]) + 1)):
        bad.append("steps are not numbered 1..n")
    if rec["verification"]["after_failing"] != 0:
        bad.append("fix does not clear every check")
    if (rec["root_cause"] == "none") != (not rec["steps"]):
        bad.append("healthy and steps disagree")
    return bad
