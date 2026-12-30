"""Reads `terraform show -json` output and decides whether the change can merge."""

from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass

from .cost import monthly

STATEFUL = {"aws_db_instance", "aws_rds_cluster", "aws_dynamodb_table", "aws_s3_bucket", "aws_efs_file_system", "aws_sqs_queue"}
NEEDS_ALARM = {"aws_ecs_service": "ServiceName", "aws_lambda_function": "FunctionName", "aws_db_instance": "DBInstanceIdentifier"}
WEB_PORTS = {80, 443}
MAX_RESOURCES = 300
AREAS = ("Security", "Reliability", "Observability", "Cost")


class BadPlan(ValueError):
    pass


@dataclass
class Finding:
    id: str
    address: str
    area: str
    level: str  # "block" stops the merge, "review" asks a platform engineer, "note" only informs
    title: str
    plain: str
    tradeoff: str
    fix: str


def action_of(actions: list) -> str:
    if "delete" in actions and "create" in actions:
        return "replace"
    return str(actions[0]) if actions else "no-op"


def parse(plan: object) -> list[dict]:
    if not isinstance(plan, dict) or not isinstance(plan.get("resource_changes"), list):
        raise BadPlan("plan.resource_changes must be a list, as in the output of `terraform show -json`")
    items = plan["resource_changes"]
    if len(items) > MAX_RESOURCES:
        raise BadPlan(f"plan.resource_changes has {len(items)} entries; the limit is {MAX_RESOURCES}")
    out = []
    for i, item in enumerate(items):
        change = item.get("change") if isinstance(item, dict) else None
        if not isinstance(change, dict) or not isinstance(change.get("actions"), list) or not item.get("address") or not item.get("type"):
            raise BadPlan(f"plan.resource_changes[{i}] needs address, type and change.actions")
        before, after = change.get("before"), change.get("after")
        out.append({
            "address": str(item["address"]),
            "type": str(item["type"]),
            "action": action_of(change["actions"]),
            "before": before if isinstance(before, dict) else {},
            "after": after if isinstance(after, dict) else {},
        })
    return out


def _dicts(value: object) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _statements(policy: object) -> list[dict]:
    try:
        doc = json.loads(policy) if isinstance(policy, str) else policy
    except ValueError:
        return []
    if not isinstance(doc, dict):
        return []
    found = doc.get("Statement")
    return _dicts([found] if isinstance(found, dict) else found)


def _as_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value] if isinstance(value, list) else []


def _wide(statement: dict) -> bool:
    if statement.get("Effect") != "Allow":
        return False
    actions = _as_list(statement.get("Action"))
    return any(a == "*" or a.endswith(":*") for a in actions) and "*" in _as_list(statement.get("Resource"))


def _open_ports(attrs: dict) -> list:
    ports = []
    for rule in _dicts(attrs.get("ingress")):
        if "0.0.0.0/0" in _as_list(rule.get("cidr_blocks")) and rule.get("from_port") not in WEB_PORTS:
            ports.append(rule.get("from_port"))
    return ports


def _alarmed(resource: dict, resources: list[dict]) -> bool:
    name = resource["after"].get("name") or resource["after"].get("function_name") or resource["after"].get("identifier")
    for other in resources:
        if other["type"] != "aws_cloudwatch_metric_alarm" or other["action"] == "delete":
            continue
        dims = other["after"].get("dimensions")
        if isinstance(dims, dict) and dims.get(NEEDS_ALARM[resource["type"]]) == name:
            return True
    return False


def check(resource: dict, resources: list[dict]) -> list[Finding]:
    address, rtype, action = resource["address"], resource["type"], resource["action"]
    before, after = resource["before"], resource["after"]
    out: list[Finding] = []

    def add(key: str, area: str, level: str, title: str, plain: str, tradeoff: str, fix: str) -> None:
        out.append(Finding(f"{key}:{address}", address, area, level, title, plain, tradeoff, fix))

    if rtype in STATEFUL and action in ("delete", "replace"):
        add("destroy", "Reliability", "block", "This destroys stored data",
            "Terraform will delete the store. Reverting the commit afterwards gives you an empty one.",
            "Keeping the old store costs money for a while; losing it cannot be undone.",
            "lifecycle { prevent_destroy = true }  # add the new store beside it, copy, switch, remove later")
    if action == "delete":
        return out
    if rtype in STATEFUL and action == "update" and before.get("deletion_protection") and after.get("deletion_protection") is False:
        add("protect", "Reliability", "review", "Deletion protection is being turned off",
            "One later mistake could now remove this database.",
            "Turning it off is only needed on the day you mean to delete it.",
            "deletion_protection = true")
    ports = _open_ports(after) if rtype == "aws_security_group" else []
    if ports:
        add("world", "Security", "block", f"Port {', '.join(str(p) for p in ports)} is open to the whole internet",
            "Anyone can connect to this port, not only your load balancer or your network.",
            "Direct access is handy while debugging; a tunnel gives you the same without leaving it open.",
            'cidr_blocks = ["10.0.0.0/16"]')
    if rtype == "aws_s3_bucket_public_access_block":
        flags = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")
        if any(after.get(f) is False for f in flags):
            add("public", "Security", "block", "The bucket can be made public",
                "A later policy or upload setting could expose every file in it.",
                "If something must be public, serve it through CloudFront and keep the bucket private.",
                "block_public_acls = block_public_policy = ignore_public_acls = restrict_public_buckets = true")
    if rtype in ("aws_iam_policy", "aws_iam_role_policy") and any(_wide(s) for s in _statements(after.get("policy"))):
        add("wide", "Security", "block", "The role can do everything in a service, on every resource",
            "If this service is broken into, the attacker gets far more than the one bucket or table it uses.",
            "Naming actions and resources takes ten more minutes and needs a change when the service grows.",
            'Action = ["s3:GetObject"], Resource = ["arn:aws:s3:::example-uploads/*"]')
    encrypted_field = {"aws_db_instance": "storage_encrypted", "aws_ebs_volume": "encrypted", "aws_efs_file_system": "encrypted"}.get(rtype)
    if encrypted_field and after.get(encrypted_field) is False:
        add("plaintext", "Security", "block", "Data is stored unencrypted",
            "Copies of the disk and snapshots can be read by anyone who gets them.",
            "Turning it on later means copying into a new store; now it is one line.",
            f"{encrypted_field} = true")
    if rtype == "aws_db_instance" and after.get("multi_az") is False:
        add("single_az", "Reliability", "review", "The database runs in one zone only",
            "If that AWS zone fails, the database is down until it is restored.",
            "A standby in a second zone roughly doubles the database bill.",
            "multi_az = true")
    if rtype == "aws_ecs_service" and isinstance(after.get("desired_count"), int) and after["desired_count"] < 2:
        add("one_task", "Reliability", "review", "Only one copy of the service runs",
            "A crash or a deploy leaves no copy answering.",
            "A second copy adds its cost every hour.",
            "desired_count = 2")
    if rtype in NEEDS_ALARM and action in ("create", "replace") and not _alarmed(resource, resources):
        add("no_alarm", "Observability", "review", "Nothing tells anyone when this breaks",
            "It can fail for hours and the first report comes from a user.",
            "An alarm that fires too often gets ignored, so start with one on errors and tune it.",
            'resource "aws_cloudwatch_metric_alarm" "errors" { ... }  # pages the owning team')
    if rtype == "aws_cloudwatch_log_group" and not after.get("retention_in_days"):
        add("retention", "Cost", "note", "Logs are kept for ever",
            "The log bill grows every month and old lines are seldom read.",
            "Shorter retention is cheaper; audits may need longer for some logs.",
            "retention_in_days = 30")
    return out


def apply_fix(finding_id: str, resources: list[dict]) -> None:
    """Changes the planned values the way the suggested Terraform line would."""
    key, _, address = finding_id.partition(":")
    resource = next((r for r in resources if r["address"] == address), None)
    if resource is None:
        return
    after = resource["after"]
    if key == "destroy":
        resource["action"], resource["after"] = "no-op", copy.deepcopy(resource["before"])
    elif key == "protect":
        after["deletion_protection"] = True
    elif key == "world":
        for rule in _dicts(after.get("ingress")):
            if rule.get("from_port") not in WEB_PORTS:
                rule["cidr_blocks"] = ["10.0.0.0/16"]
    elif key == "public":
        after.update(block_public_acls=True, block_public_policy=True, ignore_public_acls=True, restrict_public_buckets=True)
    elif key == "wide":
        after["policy"] = json.dumps({"Statement": [{"Effect": "Allow", "Action": ["s3:GetObject"], "Resource": ["arn:aws:s3:::example-uploads/*"]}]})
    elif key == "plaintext":
        after["encrypted" if resource["type"] != "aws_db_instance" else "storage_encrypted"] = True
    elif key == "single_az":
        after["multi_az"] = True
    elif key == "one_task":
        after["desired_count"] = 2
    elif key == "no_alarm":
        name = after.get("name") or after.get("function_name") or after.get("identifier")
        resources.append({
            "address": f"aws_cloudwatch_metric_alarm.{address.split('.')[-1]}_errors",
            "type": "aws_cloudwatch_metric_alarm",
            "action": "create",
            "before": {},
            "after": {"dimensions": {NEEDS_ALARM[resource["type"]]: name}},
        })
    elif key == "retention":
        after["retention_in_days"] = 30


def _cost(resources: list[dict], side: str) -> dict[str, float]:
    lookup = {r["address"]: r[side] for r in resources}
    return {r["address"]: monthly(r["type"], r[side], lookup) for r in resources}


def review(plan: object, fixes: list[str] | None = None) -> dict:
    resources = parse(plan)
    for finding_id in fixes or []:
        apply_fix(finding_id, resources)
    findings = [f for r in resources if r["action"] != "no-op" for f in check(r, resources)]
    order = {"block": 0, "review": 1, "note": 2}
    findings.sort(key=lambda f: (order[f.level], AREAS.index(f.area), f.address))
    before, after = _cost(resources, "before"), _cost(resources, "after")
    costs = [
        {"address": r["address"], "before": round(before[r["address"]]), "after": round(after[r["address"]])}
        for r in resources
        if round(before[r["address"]]) != round(after[r["address"]])
    ]
    levels = {f.level for f in findings}
    verdict = "blocked" if "block" in levels else "needs review" if "review" in levels else "can merge"
    result = {
        "verdict": verdict,
        "counts": {lvl: sum(f.level == lvl for f in findings) for lvl in order},
        "findings": [asdict(f) for f in findings],
        "changes": [{"address": r["address"], "action": r["action"]} for r in resources if r["action"] != "no-op"],
        "costs": costs,
        "cost_before": round(sum(before.values())),
        "cost_after": round(sum(after.values())),
    }
    result["comment"] = comment(result)
    return result


def comment(result: dict) -> str:
    """The pull request comment, written for someone who does not work on infrastructure."""
    delta = result["cost_after"] - result["cost_before"]
    lines = [f"**Infrastructure check: {result['verdict']}**",
             f"{len(result['changes'])} resources change. Estimated monthly cost {'+' if delta >= 0 else '-'}${abs(delta):,}."]
    for f in result["findings"]:
        lines += ["", f"- **{f['title']}** (`{f['address']}`, {f['level']})", f"  {f['plain']} {f['tradeoff']}", f"  Suggested: `{f['fix']}`"]
    if not result["findings"]:
        lines += ["", "No rule matched. That is not proof the change is safe."]
    return "\n".join(lines)
