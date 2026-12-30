"""What a hostile page that escapes the browser could reach, read from a Terraform plan."""

from __future__ import annotations

import copy
import ipaddress
import json
import re

from renderreach import iam

SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|API_?KEY|PRIVATE_KEY", re.I)
SNAPSHOTS = "arn:aws:s3:::example-snapshots/*"
SECRET_ARN = "arn:aws:secretsmanager:us-east-1:111122223333:secret:example/db-password"
QUEUE = "arn:aws:sqs:us-east-1:111122223333:render-jobs"
RULE_TYPES = ("aws_security_group_rule", "aws_vpc_security_group_ingress_rule", "aws_vpc_security_group_egress_rule")

# id: (severity, title, how to fix, Terraform)
FIXES = {
    "other-snapshots": ("critical", "The worker can read other customers' snapshots", "Let the worker only add objects to the snapshot bucket.",
                        'actions   = ["s3:PutObject"]\nresources = ["arn:aws:s3:::example-snapshots/incoming/*"]'),
    "secret-read": ("critical", "The worker can read any stored secret", "Remove the secret read from the worker role.",
                    "# delete the secretsmanager:GetSecretValue statement from the worker role"),
    "plain-secret": ("high", "A token sits in the container's environment", "Keep the token out of the worker; a broker outside it makes the call.",
                     '# remove AGENT_API_TOKEN from "environment" in container_definitions'),
    "privileged": ("critical", "The browser container is privileged", "Run the browser without host privileges.", '"privileged": false'),
    "host-credentials": ("high", "The page can ask the host for its cloud credentials", "Require metadata tokens and stop the reply at the host.",
                         'metadata_options {\n  http_tokens                 = "required"\n  http_put_response_hop_limit = 1\n}'),
    "open-egress": ("high", "A captured worker can connect anywhere", "Send worker traffic through a filtering proxy only.",
                    'egress {\n  protocol        = "tcp"\n  from_port       = 3128\n  to_port         = 3128\n  security_groups = [aws_security_group.proxy.id]\n}'),
    "database-reach": ("critical", "The database accepts connections from the worker", "Admit only the API's security group, not the whole network.",
                       'ingress {\n  from_port       = 5432\n  to_port         = 5432\n  protocol        = "tcp"\n  security_groups = [aws_security_group.api.id]\n}'),
    "public-ip": ("medium", "The worker has a public address", "Place workers in private subnets.", "assign_public_ip = false"),
    "no-audit": ("medium", "Nothing records what the worker's role did", "Turn on CloudTrail and VPC flow logs.",
                 'resource "aws_cloudtrail" "org" { is_multi_region_trail = true ... }\nresource "aws_flow_log" "render" { traffic_type = "ALL" ... }'),
}
ORDER = {"critical": 0, "high": 1, "medium": 2}
VERDICTS = {"block": "Do not ship", "incomplete": "Cannot verify", "fix": "Fix before shipping", "pass": "No path found"}


class PlanError(ValueError):
    pass


def _rows(plan) -> list[dict]:
    rows = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(rows, list):
        raise PlanError("plan.resource_changes: expected a list, as printed by `terraform show -json`")
    out = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict) or not isinstance(r.get("type"), str) or not isinstance(r.get("address"), str) or not isinstance(r.get("change"), dict):
            raise PlanError(f"plan.resource_changes[{i}]: expected address, type and change")
        after = r["change"].get("after")
        if after is not None:
            if not isinstance(after, dict):
                raise PlanError(f"{r['address']}: change.after must be an object")
            out.append({"address": r["address"], "type": r["type"], "v": after, "unknown": r["change"].get("after_unknown") or {}})
    return out


def _containers(row: dict) -> list[dict]:
    raw = row["v"].get("container_definitions")
    try:
        items = json.loads(raw) if isinstance(raw, str) else raw
        assert isinstance(items, list) and all(isinstance(c, dict) for c in items)
    except (ValueError, AssertionError):
        raise PlanError(f"{row['address']}: container_definitions must be a JSON list of containers") from None
    return items


def _dicts(row: dict, key: str) -> list[dict]:
    value = row["v"].get(key) or []
    if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
        raise PlanError(f"{row['address']}: {key} must be a list of blocks")
    return value


def _apply(rows: list[dict], fixes: set, workers: list[dict], groups: set) -> None:
    for w in workers:
        items = _containers(w)
        for c in items:
            if "privileged" in fixes:
                c["privileged"] = False
            if "plain-secret" in fixes:
                c["environment"] = [e for e in c.get("environment") or [] if not SECRET_NAME.search(str(e.get("name", "")))]
        w["v"]["container_definitions"] = json.dumps(items)
    replaced = {"other-snapshots": "s3:", "secret-read": "secretsmanager:"}
    for r in rows:
        v, t = r["v"], r["type"]
        if t == "aws_iam_role_policy" and fixes & set(replaced) and isinstance(v.get("policy"), str):
            v["policy"] = _narrow(v["policy"], tuple(replaced[f] for f in fixes & set(replaced)), "other-snapshots" in fixes)
        if t == "aws_ecs_service" and "public-ip" in fixes:
            for n in _dicts(r, "network_configuration"):
                n["assign_public_ip"] = False
        if t == "aws_launch_template" and "host-credentials" in fixes:
            v["metadata_options"] = [{"http_tokens": "required", "http_put_response_hop_limit": 1}]
        if t == "aws_security_group" and v.get("id") in groups and "open-egress" in fixes:
            v["egress"] = []
        if t == "aws_security_group" and v.get("id") not in groups and "database-reach" in fixes:
            v["ingress"] = [g for g in _dicts(r, "ingress") if not _admits_worker(g, groups)]
    if "no-audit" in fixes:
        rows += [{"address": f"{t}.added", "type": t, "v": {}, "unknown": {}} for t in ("aws_cloudtrail", "aws_flow_log")]


def _narrow(document: str, prefixes: tuple, put_back: bool) -> str:
    try:
        doc = json.loads(document)
        kept = []
        for s in doc["Statement"]:
            actions = [s["Action"]] if isinstance(s["Action"], str) else s["Action"]
            left = [a for a in actions if s["Effect"] == "Deny" or not (a == "*" or a.lower().startswith(prefixes))]
            if left:
                kept.append({**s, "Action": left})
        if put_back:
            kept.append({"Effect": "Allow", "Action": "s3:PutObject", "Resource": "arn:aws:s3:::example-snapshots/incoming/*"})
        return json.dumps({**doc, "Statement": kept})
    except (ValueError, TypeError, KeyError, AttributeError):
        return document


def _admits_worker(rule: dict, groups: set) -> bool:
    if groups & set(rule.get("security_groups") or []):
        return True
    for cidr in rule.get("cidr_blocks") or []:
        try:
            net = ipaddress.ip_network(str(cidr), strict=False)
        except ValueError:
            continue
        if net.prefixlen == 0 or net.is_private:
            return True
    return False


def _covers_db(rule: dict) -> bool:
    if str(rule.get("protocol")) == "-1":
        return True
    low, high = rule.get("from_port"), rule.get("to_port")
    return isinstance(low, int) and isinstance(high, int) and any(low <= p <= high for p in (3306, 5432, 27017))


def review(plan, fixes=()) -> dict:
    fixes = set(fixes)
    if fixes - set(FIXES):
        raise PlanError(f"fixes: unknown fix {sorted(fixes - set(FIXES))[0]!r}")
    rows = _rows(copy.deepcopy(plan))
    tasks = [r for r in rows if r["type"] == "aws_ecs_task_definition"]
    workers = [r for r in tasks if (r["v"].get("tags") or {}).get("untrusted_input") == "true"] or tasks
    if not workers:
        raise PlanError("plan: no aws_ecs_task_definition found, so there is no render worker to review")
    roles = {str(w["v"].get("task_role_arn") or "").rsplit("/", 1)[-1] for w in workers} - {""}
    groups = {g for r in rows if r["type"] == "aws_ecs_service" for n in _dicts(r, "network_configuration") for g in n.get("security_groups") or []}
    _apply(rows, fixes, workers, groups)

    found: dict[str, list[str]] = {}
    gaps: list[str] = []
    statements: list[iam.Statement] = []

    def hit(key: str, evidence: str) -> None:
        found.setdefault(key, []).append(evidence)

    for r in rows:
        if r["type"] in ("aws_iam_role_policy", "aws_iam_role_policy_attachment") and (r["v"].get("role") in roles or r["unknown"].get("role")):
            if r["type"] == "aws_iam_role_policy_attachment":
                gaps.append(f"{r['address']}: an attached policy is not written out in the plan")
                continue
            if r["unknown"].get("policy"):
                gaps.append(f"{r['address']}: the policy is only known after apply")
                continue
            try:
                statements += iam.statements(r["v"].get("policy"), r["address"])
            except (ValueError, TypeError) as exc:
                gaps.append(f"{r['address']}: policy could not be read ({str(exc)[:80]})")

    for key, action, arn in (("other-snapshots", "s3:GetObject", SNAPSHOTS), ("secret-read", "secretsmanager:GetSecretValue", SECRET_ARN)):
        st = iam.allowed(statements, action, arn)
        if st:
            hit(key, f"{st.source} allows {', '.join(st.actions)} on {', '.join(st.resources)}, which includes {action}")
    if not roles:
        gaps.append(f"{workers[0]['address']}: no task_role_arn, so its permissions are unknown")
    elif not any(r["type"].startswith("aws_iam_role_policy") and r["v"].get("role") in roles for r in rows):
        gaps.append(f"{workers[0]['address']}: no policy for its role is in the plan")
    if not groups:
        gaps.append("the worker's security groups are not in the plan, so its network reach is unknown")
    known = {r["v"].get("id") for r in rows if r["type"] == "aws_security_group"}
    for g in sorted(groups - known):
        gaps.append(f"security group {g} is used by a service but its rules are not in the plan")
    for r in rows:
        if r["type"] in RULE_TYPES:
            gaps.append(f"{r['address']}: separate rule resources are not read")

    for w in workers:
        for c in _containers(w):
            if c.get("privileged"):
                hit("privileged", f"{w['address']}: container {c.get('name')!r} has privileged = true")
            for e in c.get("environment") or []:
                if isinstance(e, dict) and SECRET_NAME.search(str(e.get("name", ""))) and e.get("value"):
                    hit("plain-secret", f"{w['address']}: {e['name']} is set in plain text (value not shown)")
    for r in rows:
        v, t = r["v"], r["type"]
        if t == "aws_ecs_service":
            for n in _dicts(r, "network_configuration"):
                if n.get("assign_public_ip"):
                    hit("public-ip", f"{r['address']}: assign_public_ip = true")
        elif t == "aws_launch_template":
            m = (_dicts(r, "metadata_options") or [{}])[0]
            limit = m.get("http_put_response_hop_limit") or 1
            if m.get("http_tokens") != "required" or (isinstance(limit, int) and limit > 1):
                hit("host-credentials", f"{r['address']}: http_tokens = {m.get('http_tokens', 'optional')}, hop limit {limit}")
        elif t == "aws_security_group" and v.get("id") in groups:
            for g in _dicts(r, "egress"):
                if "0.0.0.0/0" in (g.get("cidr_blocks") or []) and str(g.get("protocol")) == "-1":
                    hit("open-egress", f"{r['address']}: egress allows every protocol to 0.0.0.0/0")
        elif t == "aws_security_group":
            for g in _dicts(r, "ingress"):
                if _covers_db(g) and _admits_worker(g, groups):
                    source = ", ".join(map(str, (g.get("cidr_blocks") or []) + (g.get("security_groups") or [])))
                    hit("database-reach", f"{r['address']}: port {g.get('from_port')} is open to {source}")
    for kind, what in (("aws_cloudtrail", "CloudTrail trail"), ("aws_flow_log", "VPC flow log")):
        if not any(r["type"] == kind for r in rows):
            hit("no-audit", f"the plan has no {what}")

    findings = [{"id": k, "severity": FIXES[k][0], "title": FIXES[k][1], "evidence": found[k], "fix": FIXES[k][2], "terraform": FIXES[k][3]}
                for k in sorted(found, key=lambda k: (ORDER[FIXES[k][0]], k))]
    verdict = "block" if any(f["severity"] == "critical" for f in findings) else "incomplete" if gaps else "fix" if findings else "pass"
    return {"verdict": verdict, "label": VERDICTS[verdict], "findings": findings, "gaps": gaps, "workers": [w["address"] for w in workers],
            "checks": len(FIXES), "applied": sorted(fixes)}
