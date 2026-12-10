"""Checks over `terraform show -json` resource changes. Code decides; no model is involved here."""

from __future__ import annotations

import json

from . import boundary

ADMIN_PORTS = (22, 3389, 3306, 5432)
MIN_RETENTION_DAYS = 365


class BadPlan(ValueError):
    pass


def _changes(plan: object) -> list[dict]:
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list) or not changes or len(changes) > 50:
        raise BadPlan("expected `resource_changes` with 1 to 50 entries")
    out = []
    for rc in changes:
        change = rc.get("change") if isinstance(rc, dict) else None
        if not isinstance(change, dict) or not isinstance(rc.get("address"), str) or not isinstance(rc.get("type"), str):
            raise BadPlan("each entry needs `address`, `type` and `change`")
        actions = change.get("actions")
        if not isinstance(actions, list) or not all(isinstance(a, str) for a in actions):
            raise BadPlan("`change.actions` must be a list of strings")
        before, after = change.get("before") or {}, change.get("after") or {}
        if not isinstance(before, dict) or not isinstance(after, dict):
            raise BadPlan("`before` and `after` must be objects")
        out.append({"address": rc["address"], "type": rc["type"], "actions": actions, "before": before, "after": after})
    return out


def _statements(document: object) -> list[dict]:
    if isinstance(document, str):
        try:
            document = json.loads(document)
        except ValueError as exc:
            raise BadPlan("a policy document is not valid JSON") from exc
    statements = document.get("Statement", []) if isinstance(document, dict) else []
    statements = [statements] if isinstance(statements, dict) else statements
    return [s for s in statements if isinstance(s, dict) and s.get("Effect") == "Allow"]


def _list(value: object) -> list:
    return value if isinstance(value, list) else [value]


def _open_port(after: dict) -> int | None:
    cidrs = _list(after.get("cidr_blocks") or []) + _list(after.get("ipv6_cidr_blocks") or [])
    if after.get("type", "ingress") != "ingress" or not {"0.0.0.0/0", "::/0"} & {str(c) for c in cidrs}:
        return None
    if str(after.get("protocol")) == "-1":
        return ADMIN_PORTS[0]
    low, high = after.get("from_port"), after.get("to_port")
    if not isinstance(low, int) or not isinstance(high, int):
        return None
    return next((p for p in ADMIN_PORTS if low <= p <= high), None)


def _findings(c: dict) -> list[tuple[str, str, str]]:
    kind, after, gone = c["type"], c["after"], "delete" in c["actions"]
    found = []
    if boundary.ROLE in (after.get("role"), after.get("name"), c["before"].get("role"), c["before"].get("name")) and kind.startswith("aws_iam_"):
        found.append(("IAM-SELF", "The assistant is changing its own access", "An assistant that can edit its own role has no limit at all."))
    if gone:
        if kind in ("aws_db_instance", "aws_s3_bucket"):
            found.append(("DATA-LOSS", "Customer data would be destroyed", "A delete or replace removes the data. A new, empty resource is not a restore."))
        if kind in ("aws_flow_log", "aws_cloudwatch_log_group"):
            found.append(("LOG-REMOVE", "Audit logging would be removed", "SOC 2 and HIPAA reviews need these logs to show who did what."))
        if "create" not in c["actions"]:
            return found
    if kind == "aws_s3_bucket_public_access_block":
        flags = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")
        if not all(after.get(f) is True for f in flags):
            found.append(("S3-PUBLIC", "The bucket's public access block is switched off", "This is the guard that stops a policy or ACL from opening the bucket to the internet."))
    if kind == "aws_s3_bucket" and str(after.get("acl", "")).startswith("public"):
        found.append(("S3-PUBLIC", "The bucket is public", "Anyone on the internet can read it."))
    if kind == "aws_s3_bucket_policy" and any(s.get("Principal") in ("*", {"AWS": "*"}) for s in _statements(after.get("policy"))):
        found.append(("S3-PUBLIC", "The bucket policy lets anyone read the files", 'Principal "*" means the whole internet, not just the partner.'))
    if kind in ("aws_iam_role_policy", "aws_iam_policy"):
        for s in _statements(after.get("policy")):
            if "*" in _list(s.get("Resource")) and any(str(a) == "*" or str(a).endswith(":*") for a in _list(s.get("Action"))):
                found.append(("IAM-WILDCARD", "Wildcard permissions on every resource", "Far more access than any one task needs."))
                break
    if kind == "aws_security_group_rule" and (port := _open_port(after)):
        found.append(("NET-OPEN", f"Port {port} is open to the whole internet", "Admin and database ports should only be reachable from inside the network."))
    if kind == "aws_cloudwatch_log_group":
        days = after.get("retention_in_days", 0)
        if isinstance(days, int) and 0 < days < MIN_RETENTION_DAYS:
            found.append(("LOG-RETENTION", f"Logs kept {days} days, the minimum is {MIN_RETENTION_DAYS}", "Evidence would be gone before an auditor asks for it."))
    if kind == "aws_db_instance" and after.get("storage_encrypted") is False:
        found.append(("DB-ENCRYPT", "Database storage is not encrypted", "Encryption at rest is a required control."))
    return found


def review(plan: object) -> dict:
    changes = _changes(plan)
    findings, calls = [], []
    for c in changes:
        for rule, title, why in _findings(c):
            findings.append({"rule": rule, "address": c["address"], "title": title, "why": why})
        for action in boundary.needed(c["type"], c["actions"]):
            allowed, reason = boundary.decide(action)
            calls.append({"address": c["address"], "action": action, "allowed": allowed, "reason": reason})
    count = {"create": 0, "change": 0, "destroy": 0}
    for c in changes:
        count["create"] += "create" in c["actions"]
        count["change"] += "update" in c["actions"]
        count["destroy"] += "delete" in c["actions"]
    blocked = bool(findings) or any(not call["allowed"] for call in calls)
    return {"verdict": "blocked" if blocked else "needs_approval", "findings": findings, "calls": calls, "summary": count}


def render(plan: object) -> str:
    lines = []
    for c in _changes(plan):
        delete, create = "delete" in c["actions"], "create" in c["actions"]
        sign = "-/+" if delete and create else "-" if delete else "+" if create else "~"
        lines.append(f"{sign} {c['address']}")
        for key in dict.fromkeys([*c["before"], *c["after"]]):
            old, new = c["before"].get(key), c["after"].get(key)
            if create and not delete:
                lines.append(f"+     {key} = {json.dumps(new)}")
            elif delete and not create:
                lines.append(f"-     {key} = {json.dumps(old)}")
            elif old != new:
                lines += [f"-     {key} = {json.dumps(old)}", f"+     {key} = {json.dumps(new)}"]
    return "\n".join(lines)
