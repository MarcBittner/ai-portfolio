"""Policy checks over `terraform show -json` plan output (resource_changes only)."""

from __future__ import annotations

REQUIRED_TAGS = ("owner", "service", "env")
ADMIN_PORTS = {22, 3389, 5432, 3306}


class BadPlan(ValueError):
    pass


def _after(rc: dict) -> dict:
    return (rc.get("change") or {}).get("after") or {}


def _actions(rc: dict) -> list[str]:
    return (rc.get("change") or {}).get("actions") or []


def _finding(rule: str, rc: dict, why: str) -> dict:
    return {"rule": rule, "address": rc.get("address", "?"), "why": why}


def check(rc: dict) -> list[dict]:
    t, a, out = rc.get("type", ""), _after(rc), []
    destroys = "delete" in _actions(rc)
    tags = a.get("tags") or {}
    if t in {"aws_s3_bucket", "aws_db_instance", "aws_instance", "aws_eks_cluster", "aws_sqs_queue"} and not destroys:
        missing = [k for k in REQUIRED_TAGS if k not in tags]
        if missing:
            out.append(_finding("TAGS", rc, "missing tags: " + ", ".join(missing) + " (cost and on-call routing need them)"))
    if t == "aws_s3_bucket_public_access_block" and not all(a.get(k, False) for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")):
        out.append(_finding("S3-PUBLIC", rc, "public access block is not fully on"))
    if t == "aws_s3_bucket" and a.get("acl") in {"public-read", "public-read-write"}:
        out.append(_finding("S3-PUBLIC", rc, "bucket ACL is public"))
    if t == "aws_db_instance":
        if not destroys and not a.get("storage_encrypted"):
            out.append(_finding("DB-ENCRYPT", rc, "storage is not encrypted"))
        if not destroys and a.get("publicly_accessible"):
            out.append(_finding("DB-PUBLIC", rc, "database is publicly accessible"))
        if not destroys and int(a.get("backup_retention_period", 0) or 0) < 7:
            out.append(_finding("DB-BACKUP", rc, "backup retention under 7 days"))
    if t == "aws_security_group_rule" and a.get("type") == "ingress" and "0.0.0.0/0" in (a.get("cidr_blocks") or []) and any(int(a.get("from_port", 0)) <= p <= int(a.get("to_port", 0)) for p in ADMIN_PORTS):
        out.append(_finding("SG-OPEN", rc, f"port {a.get('from_port')} open to the internet"))
    if t == "aws_iam_policy" and '"Action": "*"' in str(a.get("policy", "")).replace("'", '"'):
        out.append(_finding("IAM-WILDCARD", rc, "policy allows every action"))
    if t == "aws_cloudwatch_log_group" and not destroys and int(a.get("retention_in_days", 0) or 0) < 365:
        out.append(_finding("LOG-RETENTION", rc, "log retention under 365 days loses audit evidence"))
    return out


def review(plan: dict) -> dict:
    changes = plan.get("resource_changes")
    if not isinstance(changes, list) or not changes or not all(isinstance(c, dict) for c in changes):
        raise BadPlan("plan needs a non-empty resource_changes list")
    findings = [f for rc in changes for f in check(rc)]
    return {"verdict": "blocked" if findings else "ready", "findings": findings, "resources": len(changes)}


def render(plan: dict) -> str:
    sign = {"create": "+", "delete": "-", "update": "~"}
    lines = []
    for rc in plan.get("resource_changes", []):
        acts = _actions(rc)
        mark = sign.get(acts[0] if acts else "update", "~")
        lines.append(f"{mark} {rc.get('address', '?')}  ({'/'.join(acts) or 'update'})")
    return "\n".join(lines)
