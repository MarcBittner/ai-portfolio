"""Checks a `terraform show -json` plan for ways it would expose or lose a Postgres database."""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass

PORT = 5432
SG_TYPES = {"aws_security_group", "aws_security_group_rule", "aws_vpc_security_group_ingress_rule"}
APP_SG = "aws_security_group.rails_app.id"
WORLD = {"0.0.0.0/0", "::/0"}


@dataclass
class Finding:
    rule: str
    address: str
    title: str
    why: str
    hipaa: str
    fixable: bool
    patient_data: bool


class BadPlan(ValueError):
    pass


def _changes(plan: dict) -> list[dict]:
    rcs = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(rcs, list):
        raise BadPlan("expected the JSON from `terraform show -json plan.out`, with a resource_changes list")
    return rcs


def _patient_data(attrs: dict) -> bool:
    return str((attrs.get("tags") or {}).get("data_class", "")).lower() == "phi"


def _world_on_postgres(rtype: str, a: dict) -> bool:
    def covers(rule: dict) -> bool:
        if str(rule.get("protocol", rule.get("ip_protocol", "tcp"))) == "-1":
            return True
        lo, hi = rule.get("from_port"), rule.get("to_port", rule.get("from_port"))
        return lo is not None and int(lo) <= PORT <= int(hi if hi is not None else lo)

    def world(rule: dict) -> bool:
        cidrs = list(rule.get("cidr_blocks") or []) + list(rule.get("ipv6_cidr_blocks") or [])
        cidrs += [rule.get("cidr_ipv4"), rule.get("cidr_ipv6")]
        return bool(WORLD & {c for c in cidrs if c})

    if rtype == "aws_security_group":
        return any(covers(r) and world(r) for r in a.get("ingress") or [])
    if rtype == "aws_security_group_rule" and a.get("type", "ingress") != "ingress":
        return False
    return covers(a) and world(a)


def check_resource(address: str, rtype: str, actions: list[str], before: dict, after: dict) -> list[Finding]:
    phi = _patient_data(after) or _patient_data(before)
    out: list[Finding] = []

    def add(rule: str, title: str, why: str, hipaa: str, fixable: bool = True) -> None:
        out.append(Finding(rule, address, title, why, hipaa, fixable, phi))

    if rtype == "aws_db_instance":
        if "delete" in actions:
            add("DB-DESTROY", "Destroys the database",
                "Terraform would delete this database. Reverting the commit brings back an empty one. Split the change: build the new one, copy, switch, remove the old one later.",
                "164.308(a)(7)(ii)(A) data backup", fixable=False)
            if "create" not in actions:
                return out
        if after.get("publicly_accessible"):
            add("DB-PUBLIC", "Database gets a public address", "The database can be reached from the internet; only a password stands between it and anyone.", "164.312(a)(1) access control")
        if not after.get("storage_encrypted"):
            replica_or_new = actions == ["create"]
            add("DB-ENCRYPT", "Storage is not encrypted",
                "Disks and snapshots are stored in the clear." + ("" if replica_or_new else " An existing database cannot be encrypted in place; restore an encrypted snapshot copy instead."),
                "164.312(a)(2)(iv) encryption", fixable=replica_or_new)
        if not after.get("replicate_source_db"):
            if (after.get("backup_retention_period") or 0) < 7:
                add("DB-BACKUP", "Backups kept under 7 days",
                    f"Retention is {after.get('backup_retention_period') or 0} days, so point-in-time recovery is short or off.", "164.308(a)(7)(ii)(A) data backup")
            if not after.get("deletion_protection"):
                add("DB-PROTECT", "Deletion protection is off", "One wrong apply or console click can delete the database.", "164.308(a)(7)(ii)(A) data backup")
    if rtype in SG_TYPES and "delete" not in actions and _world_on_postgres(rtype, after):
        add("NET-5432", "Postgres port open to the internet", "The firewall rule lets any address connect to port 5432.", "164.312(e)(1) transmission security")
    if rtype == "aws_db_parameter_group" and "delete" not in actions:
        for p in after.get("parameter") or []:
            if p.get("name") == "rds.force_ssl" and str(p.get("value")) != "1":
                add("DB-TLS", "Unencrypted connections allowed", "rds.force_ssl is off, so patient records can cross the network in plain text.", "164.312(e)(1) transmission security")
    return out


def review(plan: dict) -> dict:
    findings: list[Finding] = []
    checked = 0
    for rc in _changes(plan):
        try:
            actions = list(rc["change"]["actions"])
            if actions in (["no-op"], ["read"]):
                continue
            checked += 1
            findings += check_resource(rc["address"], rc["type"], actions, rc["change"].get("before") or {}, rc["change"].get("after") or {})
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise BadPlan(f"malformed resource change: {exc}") from exc
    findings.sort(key=lambda f: (f.fixable, not f.patient_data, f.rule))
    return {"verdict": "block" if findings else "pass", "checked": checked, "findings": [asdict(f) for f in findings]}


# The only attributes a fix may set, and the only values it may set them to.
SAFE = {
    "publicly_accessible": lambda v: v is False,
    "storage_encrypted": lambda v: v is True,
    "deletion_protection": lambda v: v is True,
    "backup_retention_period": lambda v: type(v) is int and 7 <= v <= 35,
    "cidr_blocks": lambda v: v in (None, []),
    "ipv6_cidr_blocks": lambda v: v in (None, []),
    "cidr_ipv4": lambda v: v is None,
    "cidr_ipv6": lambda v: v is None,
    "source_security_group_id": lambda v: v == APP_SG,
    "referenced_security_group_id": lambda v: v == APP_SG,
    "ingress": lambda v: isinstance(v, list) and all(r.get("security_groups") == [APP_SG] and not r.get("cidr_blocks") for r in v),
    "parameter": lambda v: isinstance(v, list) and all(isinstance(p, dict) and (p.get("name") != "rds.force_ssl" or str(p.get("value")) == "1") for p in v),
}


def draft_fix(plan: dict) -> dict:
    """Returns {address: {attribute: new value}} for every finding that has a safe edit."""
    by_address = {rc["address"]: rc for rc in _changes(plan)}
    edits: dict[str, dict] = {}
    for f in review(plan)["findings"]:
        if not f["fixable"]:
            continue
        rc = by_address[f["address"]]
        after, e = rc["change"].get("after") or {}, edits.setdefault(f["address"], {})
        if f["rule"] == "DB-PUBLIC":
            e["publicly_accessible"] = False
        elif f["rule"] == "DB-ENCRYPT":
            e["storage_encrypted"] = True
        elif f["rule"] == "DB-BACKUP":
            e["backup_retention_period"] = 14
        elif f["rule"] == "DB-PROTECT":
            e["deletion_protection"] = True
        elif f["rule"] == "DB-TLS":
            e["parameter"] = [{**p, "value": "1"} if p.get("name") == "rds.force_ssl" else p for p in after["parameter"]]
        elif rc["type"] == "aws_security_group":
            e["ingress"] = [{"from_port": r.get("from_port"), "to_port": r.get("to_port"), "protocol": r.get("protocol", "tcp"), "security_groups": [APP_SG]}
                            if _world_on_postgres("aws_security_group", {"ingress": [r]}) else r for r in after["ingress"]]
        elif rc["type"] == "aws_security_group_rule":
            e.update(cidr_blocks=None, source_security_group_id=APP_SG)
            if after.get("ipv6_cidr_blocks"):
                e["ipv6_cidr_blocks"] = None
        else:
            e.update(cidr_ipv4=None, referenced_security_group_id=APP_SG)
            if after.get("cidr_ipv6"):
                e["cidr_ipv6"] = None
    return {a: e for a, e in edits.items() if e}


def apply_edits(plan: dict, edits: dict) -> dict:
    patched = copy.deepcopy(plan)
    for rc in _changes(patched):
        if rc["address"] in edits:
            rc["change"]["after"] = {**(rc["change"].get("after") or {}), **edits[rc["address"]]}
    return patched


def verify(plan: dict, edits: object) -> dict:
    """A fix from anyone (code or model) is accepted only if it passes all of these."""
    problems: list[str] = []
    if not isinstance(edits, dict) or not edits or not all(isinstance(v, dict) for v in edits.values()):
        return {"accepted": False, "problems": ["The proposal is not a map of resource to changed attributes."]}
    known = {rc["address"] for rc in _changes(plan)}
    for address, attrs in edits.items():
        if address not in known:
            problems.append(f"It edits {address}, which is not in the plan.")
        for k, v in attrs.items():
            try:
                ok = k in SAFE and SAFE[k](v)
            except (AttributeError, TypeError):
                ok = False
            if not ok:
                problems.append(f"It sets {k} on {address} to a value the gate does not allow.")
    if problems:
        return {"accepted": False, "problems": problems}
    patched = apply_edits(plan, edits)
    before = {(f["rule"], f["address"]) for f in review(plan)["findings"]}
    left = review(patched)["findings"]
    problems += [f"Still open: {f['title'].lower()} on {f['address']}." for f in left if f["fixable"]]
    problems += [f"New problem: {f['title'].lower()} on {f['address']}." for f in left if (f["rule"], f["address"]) not in before]
    return {"accepted": not problems, "problems": problems, "remaining": left, "plan": patched}
