"""Reads `terraform show -json` output for RDS Postgres and decides whether the apply may go ahead."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

DB_TYPES = {"aws_db_instance", "aws_rds_cluster", "aws_rds_cluster_instance"}
RANK = {"allow": 0, "approve": 1, "block": 2}


class BadPlan(ValueError):
    pass


@dataclass
class Finding:
    address: str
    level: str
    text: str
    fix: str


@dataclass
class Gate:
    verdict: str
    findings: list[Finding] = field(default_factory=list)
    changes: int = 0

    def as_dict(self) -> dict:
        return asdict(self)


def _action(actions: list[str]) -> str:
    if "delete" in actions and "create" in actions:
        return "replace"
    return actions[0] if actions else "no-op"


def _major(v: object) -> str:
    return str(v or "").split(".")[0]


def check_resource(rc: dict) -> list[Finding]:
    addr = rc.get("address", "?")
    ch = rc.get("change") or {}
    act = _action(ch.get("actions") or [])
    before, after = ch.get("before") or {}, ch.get("after") or {}
    out: list[Finding] = []
    if rc.get("type") not in DB_TYPES or act == "no-op":
        return out
    if act == "delete":
        out.append(Finding(addr, "block", "This apply deletes a database.", "Set deletion_protection, take a final snapshot, and retire the database in its own reviewed change."))
        return out
    if act == "replace":
        why = ""
        if before.get("allocated_storage") and after.get("allocated_storage") and after["allocated_storage"] < before["allocated_storage"]:
            why = " RDS cannot shrink storage, so lowering allocated_storage forces a replacement."
        elif before.get("identifier") != after.get("identifier"):
            why = " Changing the identifier forces a replacement."
        out.append(Finding(addr, "block", "Terraform would destroy this database and create an empty one." + why, "Keep the old identifier or storage size, or move the data first with a restore from snapshot and a controlled cutover."))
        return out
    if act == "create":
        if after.get("publicly_accessible"):
            out.append(Finding(addr, "block", "New database is publicly accessible.", "Set publicly_accessible = false and reach it through the VPC."))
        if after.get("deletion_protection") is False:
            out.append(Finding(addr, "approve", "New database has deletion protection off.", "Set deletion_protection = true."))
        return out
    if after.get("publicly_accessible") and not before.get("publicly_accessible"):
        out.append(Finding(addr, "block", "The change makes the database publicly accessible.", "Keep publicly_accessible = false."))
    if before.get("deletion_protection") and after.get("deletion_protection") is False:
        out.append(Finding(addr, "approve", "The change turns deletion protection off.", "Leave it on; turn it off only in a change that deletes the database."))
    if before.get("backup_retention_period", 1) > 0 and after.get("backup_retention_period") == 0:
        out.append(Finding(addr, "block", "Backups are turned off: point-in-time recovery stops.", "Keep backup_retention_period at 7 days or more."))
    if before.get("multi_az") and after.get("multi_az") is False:
        out.append(Finding(addr, "approve", "Multi-AZ is turned off: an AZ outage becomes an outage of the database.", "Keep Multi-AZ on for anything that holds money."))
    if before.get("instance_class") != after.get("instance_class"):
        if after.get("apply_immediately"):
            out.append(Finding(addr, "approve", f"Class change {before.get('instance_class')} to {after.get('instance_class')} with apply_immediately: it runs now, not in the maintenance window.", "Set apply_immediately = false, or schedule the apply in the low-traffic window."))
        else:
            out.append(Finding(addr, "allow", f"Class change {before.get('instance_class')} to {after.get('instance_class')} waits for the maintenance window (a failover of about a minute with Multi-AZ).", ""))
    if _major(before.get("engine_version")) != _major(after.get("engine_version")) and before.get("engine_version"):
        out.append(Finding(addr, "approve", f"Major version change {before.get('engine_version')} to {after.get('engine_version')}: it cannot be rolled back in place.", "Snapshot, rehearse on a restored copy, check extensions and the parameter group family, then apply in the window."))
    return out


def gate(plan: dict) -> Gate:
    rcs = plan.get("resource_changes")
    if not isinstance(rcs, list):
        raise BadPlan("not a terraform show -json plan: resource_changes is missing")
    findings: list[Finding] = []
    changes = 0
    for rc in rcs:
        if not isinstance(rc, dict):
            raise BadPlan("resource_changes entries must be objects")
        if _action((rc.get("change") or {}).get("actions") or []) != "no-op":
            changes += 1
        findings.extend(check_resource(rc))
    verdict = max((f.level for f in findings), key=lambda x: RANK[x], default="allow")
    findings.sort(key=lambda f: -RANK[f.level])
    return Gate(verdict, findings, changes)


def plan_for_resize(db_name: str, before_class: str, after_class: str, *, apply_immediately: bool) -> dict:
    """The Terraform change that the resize runbook corresponds to, so the state stays in code."""
    ident = db_name.replace("-", "_")
    return {"resource_changes": [{"address": f"aws_db_instance.{ident}", "type": "aws_db_instance", "change": {"actions": ["update"], "before": {"instance_class": before_class, "multi_az": True, "backup_retention_period": 14, "deletion_protection": True}, "after": {"instance_class": after_class, "multi_az": True, "backup_retention_period": 14, "deletion_protection": True, "apply_immediately": apply_immediately}}}]}
