"""Baseline controls (a small FedRAMP Moderate subset) checked against a Terraform plan or a live snapshot."""

from __future__ import annotations

CONTROLS = {
    "SC-28": "Data at rest is encrypted with a customer-managed key",
    "SC-7": "No admin port is open to the internet; databases are private",
    "AU-11": "Audit logs are kept at least 365 days",
    "CP-9": "Backups are kept at least 7 days",
    "AC-6": "No wildcard IAM actions",
    "CM-8": "Every resource has owner, service and env tags",
    "SI-2": "Hosts run an image no older than 30 days",
}
ADMIN_PORTS = {22, 3389, 5432, 3306}
TAGS = ("owner", "service", "env")
MAX_AMI_AGE_DAYS = 30


class BadInput(ValueError):
    pass


def _f(control: str, address: str, why: str) -> dict:
    return {"control": control, "address": address, "why": why}


def check_resource(address: str, t: str, a: dict) -> list[dict]:
    out: list[dict] = []
    if t in {"aws_s3_bucket", "aws_db_instance", "aws_instance", "aws_eks_cluster", "aws_ebs_volume"}:
        missing = [k for k in TAGS if k not in (a.get("tags") or {})]
        if missing:
            out.append(_f("CM-8", address, "missing tags: " + ", ".join(missing)))
    if t in {"aws_db_instance", "aws_ebs_volume"} and not (a.get("storage_encrypted") or a.get("encrypted")):
        out.append(_f("SC-28", address, "storage is not encrypted"))
    if t in {"aws_db_instance", "aws_ebs_volume"} and (a.get("storage_encrypted") or a.get("encrypted")) and not a.get("kms_key_id"):
        out.append(_f("SC-28", address, "encrypted with the default key, not a customer-managed key"))
    if t == "aws_s3_bucket" and a.get("acl") in {"public-read", "public-read-write"}:
        out.append(_f("SC-7", address, "bucket ACL is public"))
    if t == "aws_db_instance":
        if a.get("publicly_accessible"):
            out.append(_f("SC-7", address, "database is publicly accessible"))
        if int(a.get("backup_retention_period", 0) or 0) < 7:
            out.append(_f("CP-9", address, "backup retention under 7 days"))
    if t == "aws_security_group_rule" and a.get("type") == "ingress" and "0.0.0.0/0" in (a.get("cidr_blocks") or []) and any(int(a.get("from_port", 0)) <= p <= int(a.get("to_port", 0)) for p in ADMIN_PORTS):
        out.append(_f("SC-7", address, f"port {a.get('from_port')} open to the internet"))
    if t == "aws_iam_policy" and '"Action": "*"' in str(a.get("policy", "")).replace("'", '"'):
        out.append(_f("AC-6", address, "policy allows every action"))
    if t == "aws_cloudwatch_log_group" and int(a.get("retention_in_days", 0) or 0) < 365:
        out.append(_f("AU-11", address, "log retention under 365 days loses audit evidence"))
    if t == "aws_instance" and int(a.get("ami_age_days", 0) or 0) > MAX_AMI_AGE_DAYS:
        out.append(_f("SI-2", address, f"image is {a.get('ami_age_days')} days old; limit {MAX_AMI_AGE_DAYS}"))
    return out


def audit_plan(plan: dict) -> dict:
    changes = plan.get("resource_changes")
    if not isinstance(changes, list) or not changes or not all(isinstance(c, dict) for c in changes):
        raise BadInput("plan needs a non-empty resource_changes list")
    findings, checked = [], 0
    for rc in changes:
        if "delete" in ((rc.get("change") or {}).get("actions") or []):
            continue
        checked += 1
        findings += check_resource(rc.get("address", "?"), rc.get("type", ""), (rc.get("change") or {}).get("after") or {})
    return report(findings, checked)


def report(findings: list[dict], checked: int) -> dict:
    failing = sorted({f["control"] for f in findings})
    return {
        "checked": checked,
        "findings": findings,
        "controls": [{"id": c, "text": t, "status": "FAIL" if c in failing else "PASS"} for c, t in CONTROLS.items()],
        "verdict": "audit-ready" if not findings else "not audit-ready",
    }
