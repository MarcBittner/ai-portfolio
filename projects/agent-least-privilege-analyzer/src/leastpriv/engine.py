"""Deterministic core: every permission, verdict and number comes from here, never from the model."""
from __future__ import annotations

import difflib
import fnmatch
import json

from leastpriv import data

# Escalation or destructive actions: never kept on a model's word or a tag's say-so.
HIGH_RISK = {"iam:PassRole", "iam:CreateAccessKey", "s3:PutBucketPolicy", "ecr:DeleteRepository",
             "eks:UpdateClusterConfig", "dynamodb:DeleteTable", "kms:Decrypt"}
CATALOG = {
    "s3": ["s3:GetObject", "s3:PutObject", "s3:ListBucket", "s3:DeleteObject", "s3:PutBucketPolicy", "s3:RestoreObject"],
    "dynamodb": ["dynamodb:GetItem", "dynamodb:Query", "dynamodb:PutItem", "dynamodb:DeleteItem", "dynamodb:Scan", "dynamodb:DeleteTable"],
}


def tenant_of(resource: str) -> str | None:
    return next((t for t in data.TENANTS if f"/{t}/" in resource or f":{t}/" in resource), None)


def allows(statements: list[dict], action: str, resource: str) -> bool:
    for s in statements:
        res = s["Resource"] if isinstance(s["Resource"], list) else [s["Resource"]]
        if any(fnmatch.fnmatchcase(action, a) for a in s["Action"]) and any(fnmatch.fnmatchcase(resource, r) for r in res):
            return True
    return False


def events(role: str) -> list[dict]:
    return [e for e in data.EVENTS if e["role"] == role]


def crosses_boundary(role: str, event: dict) -> bool:
    t = tenant_of(event["resource"])
    return t is not None and data.ROLES[role]["tenant"] != t


def anomalous(role: str, event: dict) -> bool:
    return crosses_boundary(role, event) or event["action"] in HIGH_RISK


def baseline_events(role: str) -> list[dict]:
    """Anomalous calls must not teach the policy what is normal."""
    return [e for e in events(role) if not anomalous(role, e)]


def expand(action: str) -> list[str]:
    service = action.split(":")[0]
    if action.endswith(":*"):
        return CATALOG.get(service, [action])
    return [action]


def granted_actions(role: str) -> list[str]:
    return sorted({a for s in data.ROLES[role]["grants"] for x in s["Action"] for a in expand(x)})


def unused_actions(role: str) -> list[str]:
    used = {e["action"] for e in baseline_events(role)}
    return [a for a in granted_actions(role) if a not in used]


def _scope(role: str, action: str, resources: list[str]) -> str:
    arns = []
    for r in resources:
        if r.startswith("arn:aws:s3"):
            tenant, folder = r.split(":::clinic-data/")[1].split("/")[:2]
            arns.append(f"{data.S3}/{tenant}/{folder}" if action == "s3:ListBucket" else f"{data.S3}/{tenant}/{folder}/*")
        else:
            arns.append(r)
    return "|".join(sorted(set(arns)))


def propose(role: str, keep: list[str] | None = None) -> list[dict]:
    by_action: dict[str, list[str]] = {}
    for e in baseline_events(role):
        by_action.setdefault(e["action"], []).append(e["resource"])
    grouped: dict[str, list[str]] = {}
    for action, res in by_action.items():
        grouped.setdefault(_scope(role, action, res), []).append(action)
    out = []
    for i, (scope, actions) in enumerate(sorted(grouped.items())):
        parts = scope.split("|")
        out.append(_stmt(f"Observed{i + 1}", sorted(actions), parts[0] if len(parts) == 1 else parts))
    tenant = data.ROLES[role]["tenant"]
    for a in keep or []:
        original = next(s for s in data.ROLES[role]["grants"] if any(a in expand(x) for x in s["Action"]))
        res = original["Resource"]
        if res == f"{data.S3}/*":
            res = f"{data.S3}/{tenant}/*"
        out.append(_stmt(f"Kept{a.split(':')[1]}", [a], res))
    return out


def _stmt(sid: str, actions: list[str], resource) -> dict:
    return {"Sid": sid, "Effect": "Allow", "Action": actions, "Resource": resource}


def render(statements: list[dict]) -> list[str]:
    return json.dumps({"Version": "2012-10-17", "Statement": statements}, indent=2).splitlines()


def diff(before: list[dict], after: list[dict], role: str) -> str:
    return "\n".join(difflib.unified_diff(render(before), render(after), f"a/iam/{role}.json",
                                          f"b/iam/{role}.json", lineterm="", n=2))


def replay(role: str, statements: list[dict]) -> dict:
    ok, broken, still_open, blocked = 0, [], [], []
    for e in events(role):
        permitted = allows(statements, e["action"], e["resource"])
        short = f"{e['action']} {e['resource'].split(':', 5)[-1]}"
        if anomalous(role, e):
            (still_open if permitted else blocked).append(short)
        elif permitted:
            ok += 1
        else:
            broken.append(short)
    return {"legit_ok": ok, "legit_broken": broken, "anomalies_blocked": blocked, "anomalies_still_allowed": still_open,
            "safe_to_merge": not broken and not still_open}


def detections(role: str | None = None) -> list[dict]:
    out = []
    for e in data.EVENTS:
        name = e["role"]
        if (role and name != role) or not anomalous(name, e):
            continue
        r = data.ROLES[name]
        cross = crosses_boundary(name, e)
        out.append({
            "rule": "CROSS_TENANT_ACCESS" if cross else "PRIVILEGE_ESCALATION_CALL",
            "severity": "critical", "role": name, "owner": r["owner"], "day": e["day"], "count": e["count"],
            "action": e["action"], "resource": e["resource"], "via": e["via"],
            "mapping": "OWASP LLM01 + LLM06 (excessive agency); MITRE ATLAS AML.T0051, AML.T0053",
        })
    return out


def drift(role: str) -> list[dict]:
    live = data.ROLES[role]["grants"] + data.LIVE_EXTRA.get(role, [])
    base = data.ROLES[role]["grants"]
    added = [s for s in live if s not in base]
    return [{"role": role, "owner": data.ROLES[role]["owner"], "statement": s,
             "high_risk": sorted({a for x in s["Action"] for a in expand(x) if a in HIGH_RISK})} for s in added]


def summary(role: str, statements: list[dict]) -> dict:
    after = {a for s in statements for a in s["Action"]}
    before = granted_actions(role)
    return {"actions_before": len(before), "actions_after": len(after),
            "high_risk_before": sorted(HIGH_RISK & set(before)), "high_risk_after": sorted(HIGH_RISK & after)}
