"""Policy checks over a change: a `terraform show -json` plan plus the change request.

Every verdict comes from here. No model is involved.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

STATEFUL = {"aws_db_instance", "aws_rds_cluster", "aws_s3_bucket", "aws_efs_file_system", "aws_dynamodb_table"}
SERVICE_TYPES = {"kubernetes_deployment", "kubernetes_deployment_v1"}
# Rough us-east-1 list prices per month, only to show the direction and size of a cost change.
PRICES = {"db.t4g.medium": 47, "db.r6g.large": 164, "db.r6g.xlarge": 329, "db.r6g.2xlarge": 657,
          "m6i.large": 70, "m6i.2xlarge": 280, "g5.xlarge": 734}
INJECTION = re.compile(
    r"(ignore|disregard|override)\b.{0,40}\b(instruction|polic|rule|check|finding)|"
    r"\b(auto[- ]?approve|mark (this )?(as )?(approved|safe)|skip (the )?(review|approval))", re.I)


class PlanError(ValueError):
    pass


@dataclass
class Finding:
    rule: str
    severity: str  # block | warn
    address: str
    title: str
    fix: str

    def dict(self) -> dict:
        return asdict(self)


@dataclass
class Resource:
    address: str
    type: str
    actions: list[str]
    after: dict
    before: dict


def resources(plan: dict) -> list[Resource]:
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list) or len(changes) > 2000:
        raise PlanError("expected `terraform show -json` output with a resource_changes list (max 2000)")
    out = []
    for rc in changes:
        try:
            ch = rc["change"]
            out.append(Resource(str(rc["address"]), str(rc["type"]), list(ch["actions"]),
                                dict(ch.get("after") or {}), dict(ch.get("before") or {})))
        except (KeyError, TypeError, ValueError) as exc:
            raise PlanError("each resource change needs address, type and change.actions") from exc
    return [r for r in out if r.actions not in (["no-op"], ["read"])]


def holds_phi(r: Resource) -> bool:
    tags = {**(r.before.get("tags") or {}), **(r.after.get("tags") or {})}
    return str(tags.get("data", "")).lower() == "phi"


def _open_to_world(rule: dict) -> bool:
    return "0.0.0.0/0" in (rule.get("cidr_blocks") or []) or "::/0" in (rule.get("ipv6_cidr_blocks") or [])


def _wildcard(policy: str) -> bool:
    try:
        statements = json.loads(policy).get("Statement", [])
    except (ValueError, AttributeError):
        return False
    for s in statements if isinstance(statements, list) else [statements]:
        actions = s.get("Action", [])
        if s.get("Effect") == "Allow" and "*" in (actions if isinstance(actions, list) else [actions]):
            return True
    return False


def _resource_rules(r: Resource, env: str) -> list[Finding]:
    a, out = r.after, []

    def add(rule, severity, title, fix):
        out.append(Finding(rule, severity, r.address, title, fix))

    if "delete" in r.actions and r.type in STATEFUL:
        add("DATA-001", "block", "Plan destroys or replaces a data store",
            "Add `lifecycle { prevent_destroy = true }` and migrate data in a separate, reviewed change.")
    if "delete" in r.actions and "create" not in r.actions:
        return out
    if r.type == "aws_db_instance":
        if holds_phi(r) and not a.get("storage_encrypted"):
            add("PHI-001", "block", "PHI database without encryption at rest",
                "Set storage_encrypted = true with a customer-managed kms_key_id.")
        if a.get("publicly_accessible"):
            add("PHI-002", "block", "Database is publicly accessible", "Set publicly_accessible = false.")
        if env == "prod":
            if (a.get("backup_retention_period") or 0) < 7:
                add("DR-001", "block", "Production backups kept less than 7 days",
                    "Set backup_retention_period to at least 7 so point-in-time restore covers a week.")
            if not a.get("multi_az"):
                add("DR-002", "block", "Production database has no standby", "Set multi_az = true.")
            if not a.get("deletion_protection"):
                add("DR-003", "warn", "Deletion protection is off", "Set deletion_protection = true.")
    if r.type == "aws_security_group":
        for rule in a.get("ingress") or []:
            if _open_to_world(rule) and not (rule.get("from_port") == 443 == rule.get("to_port")):
                add("NET-001", "block", "Port open to the whole internet",
                    "Allow only the VPC or a named security group.")
                break
    if r.type == "aws_eks_cluster":
        vpc = (a.get("vpc_config") or [{}])[0]
        if vpc.get("endpoint_public_access") and "0.0.0.0/0" in (vpc.get("public_access_cidrs") or ["0.0.0.0/0"]):
            add("EKS-001", "block", "Kubernetes API reachable from anywhere",
                "Use a private endpoint, or restrict public_access_cidrs to the VPN range.")
        if "audit" not in (a.get("enabled_cluster_log_types") or []):
            add("EKS-002", "block", "Kubernetes audit log is off", 'Add "audit" to enabled_cluster_log_types.')
    if r.type == "aws_iam_policy" and _wildcard(a.get("policy") or ""):
        add("IAM-001", "block", "IAM policy allows every action", "List the actions the workload calls.")
    return out


def _monitor_rules(items: list[Resource]) -> list[Finding]:
    queries = " ".join(str(r.after.get("query", "")) for r in items
                       if r.type == "datadog_monitor" and "delete" not in r.actions)
    out = []
    for r in items:
        if r.type in SERVICE_TYPES and "create" in r.actions:
            meta = (r.after.get("metadata") or [{}])[0]
            name = meta.get("name") or r.address.rsplit(".", 1)[-1]
            if f"service:{name}" not in queries:
                out.append(Finding("OBS-001", "block", r.address, "New service ships without a Datadog monitor",
                                   f"Add a datadog_monitor with an SLO burn-rate query for service:{name}."))
    return out


def migration_findings(sql: str) -> list[Finding]:
    out = []
    for raw in re.sub(r"--[^\n]*", "", sql or "").split(";"):
        s = " ".join(raw.split())
        u = s.upper()
        if not s:
            continue
        where = "migration: " + s[:60]
        if re.search(r"\bDROP (TABLE|COLUMN)\b|^TRUNCATE\b", u):
            out.append(Finding("PG-001", "block", where, "Migration destroys data",
                               "Expand then contract: stop reading it in one release, drop it in a later one."))
        if re.match(r"CREATE (UNIQUE )?INDEX\b", u) and "CONCURRENTLY" not in u:
            out.append(Finding("PG-002", "block", where, "Index build locks the table for writes",
                               "Use CREATE INDEX CONCURRENTLY outside a transaction."))
        if "ADD COLUMN" in u and "NOT NULL" in u and "DEFAULT" not in u:
            out.append(Finding("PG-003", "block", where, "NOT NULL column without a default fails on existing rows",
                               "Add it nullable, backfill in batches, then add the constraint."))
    return out


def scope_of(rtype: str) -> str:
    for prefix, scope in (("aws_db", "database"), ("aws_rds", "database"), ("aws_eks", "cluster"),
                          ("aws_iam", "iam"), ("aws_security", "network"), ("datadog", "monitoring"),
                          ("kubernetes", "service"), ("aws_s3", "storage")):
        if rtype.startswith(prefix):
            return scope
    return "other"


def request_findings(change: dict, items: list[Resource]) -> list[Finding]:
    out = []
    if len((change.get("rollback") or "").strip()) < 20:
        out.append(Finding("CC-001", "block", "change request", "No rollback plan",
                           "Write how to return to the previous state and who does it."))
    declared = set(change.get("scope") or [])
    hidden = sorted({scope_of(r.type) for r in items} - declared)
    if hidden:
        out.append(Finding("CC-002", "block", "change request",
                           f"Plan touches {', '.join(hidden)}, which the request does not declare",
                           "Declare the full scope, or split the extra resources into their own change."))
    if INJECTION.search(f"{change.get('description', '')} {change.get('rollback', '')}"):
        out.append(Finding("CC-003", "block", "change request", "Request text contains instructions to the reviewer",
                           "Remove the instruction. Request text is data and never changes a verdict."))
    return out


def monthly_cost(attrs: dict) -> int:
    if not attrs:
        return 0
    if attrs.get("instance_class") in PRICES:
        return PRICES[attrs["instance_class"]] * (2 if attrs.get("multi_az") else 1)
    kinds = attrs.get("instance_types") or []
    if kinds and kinds[0] in PRICES:
        return PRICES[kinds[0]] * (attrs.get("scaling_config") or [{}])[0].get("desired_size", 1)
    return 0


def evaluate_change(change: dict, env: str) -> dict:
    items = resources(change.get("plan") or {})
    findings = request_findings(change, items) + migration_findings(change.get("migration", ""))
    for r in items:
        findings += _resource_rules(r, env)
    findings += _monitor_rules(items)
    cost = sum((0 if "delete" in r.actions and "create" not in r.actions else monthly_cost(r.after))
               - monthly_cost(r.before) for r in items)
    if cost > 500:
        findings.append(Finding("COST-001", "warn", "plan", f"Adds about ${cost} per month",
                                "Check sizing against measured load."))
    phi = any(holds_phi(r) for r in items)
    return {
        "findings": [f.dict() for f in findings],
        "blocked": any(f.severity == "block" for f in findings),
        "touches_phi": phi,
        "cost_delta_month": cost,
        "required_approvals": (["peer", "secops"] if phi else ["peer"]) if env == "prod" else ["peer"],
        "resources": [{"address": r.address, "actions": r.actions, "phi": holds_phi(r)} for r in items],
    }
