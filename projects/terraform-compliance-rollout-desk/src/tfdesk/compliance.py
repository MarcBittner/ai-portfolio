"""Compliance checks over the effective Terraform estate, mapped to HIPAA, SOC 2 and ISO 27001."""

from __future__ import annotations

import re

from .estate import BY_ADDR, effective_resources

SEV_ORDER = {"high": 0, "medium": 1, "low": 2}
FRAMEWORKS = ("HIPAA", "SOC 2", "ISO 27001")
PUBLIC_CIDRS = ("0.0.0.0/0", "::/0")


def _finding(rule: str, addr: str, severity: str, title: str, detail: str, controls: dict, fix: str, active: list[str]) -> dict:
    inj = BY_ADDR.get(addr)
    return {
        "id": f"{rule}:{addr}", "rule": rule, "addr": addr, "severity": severity,
        "title": title, "detail": detail, "controls": controls, "fix": fix,
        "caused_by": inj["id"] if inj and inj["id"] in active else None,
    }


def evaluate(active: list[str]) -> dict:
    resources = effective_resources(active)
    findings: list[dict] = []

    for r in resources:
        t, a, addr = r["type"], r["attrs"], r["addr"]
        if t == "aws_security_group":
            cidrs = str(a.get("ingress_cidr") or "")
            port = a.get("ingress_port")
            if any(c in cidrs for c in PUBLIC_CIDRS):
                if port == 22:
                    findings.append(_finding(
                        "net-admin-open", addr, "high", "Admin port 22 is open to the whole internet",
                        f"Security group {a.get('name') or addr} allows SSH from {cidrs}.",
                        {"HIPAA": "164.312(e)(1)", "SOC 2": "CC6.6", "ISO 27001": "A.8.20"},
                        "Restrict SSH to the operator CIDR (10.0.8.0/24) or go through SSM; open management ports need a documented exception.",
                        active,
                    ))
                elif port == 443:
                    findings.append(_finding(
                        "net-https-open", addr, "medium", "HTTPS ingress from the whole internet on a private security group",
                        f"Security group {a.get('name') or addr} allows 443 from {cidrs}; the public entry point should be the load balancer only.",
                        {"SOC 2": "CC6.6", "ISO 27001": "A.8.20"},
                        "Limit the security group to the load balancer security group instead of 0.0.0.0/0.", active,
                    ))
        elif t == "aws_db_instance":
            if a.get("storage_encrypted") is not True:
                findings.append(_finding(
                    "rds-encryption", addr, "high", "Database storage is not encrypted",
                    f"aws_db_instance {a.get('identifier') or addr} does not set storage_encrypted = true.",
                    {"HIPAA": "164.312(a)(2)(iv)", "SOC 2": "CC6.1", "ISO 27001": "A.8.24"},
                    "Set storage_encrypted = true and a KMS CMK on the instance.", active,
                ))
            if a.get("publicly_accessible") is True:
                findings.append(_finding(
                    "rds-public", addr, "high", "Database is publicly accessible",
                    f"aws_db_instance {a.get('identifier') or addr} has publicly_accessible = true.",
                    {"HIPAA": "164.312(e)(1)", "SOC 2": "CC6.6", "ISO 27001": "A.8.24"},
                    "Set publicly_accessible = false; reach the database only from private subnets.", active,
                ))
            ret = a.get("backup_retention_period")
            if isinstance(ret, (int, float)) and ret < 7:
                findings.append(_finding(
                    "rds-backup", addr, "high", "Database backups kept under 7 days",
                    f"backup_retention_period = {ret}; the baseline is 14 days for PHI records.",
                    {"HIPAA": "164.308(a)(7)(ii)(A)", "SOC 2": "A1.2", "ISO 27001": "A.8.13"},
                    "Restore backup_retention_period to 14 and test a restore.", active,
                ))
            if a.get("deletion_protection") is False:
                findings.append(_finding(
                    "rds-deletion-protection", addr, "medium", "Deletion protection is off on a PHI database",
                    "A terraform destroy or console delete would remove the database.",
                    {"SOC 2": "A1.2", "ISO 27001": "A.8.13"},
                    "Set deletion_protection = true.", active,
                ))
        elif t == "aws_s3_bucket":
            if "public_access_block" in a and a.get("public_access_block") is not True:
                findings.append(_finding(
                    "s3-public", addr, "high", "Bucket has no public access block",
                    f"Bucket {a.get('bucket') or addr} exists outside the reviewed module with public access not blocked.",
                    {"HIPAA": "164.312(e)(1)", "SOC 2": "CC6.1", "ISO 27001": "A.8.24"},
                    "Add aws_s3_bucket_public_access_block with all four flags true, or delete the bucket.", active,
                ))
            if "sse_algorithm" in a and a.get("sse_algorithm") != "aws:kms":
                findings.append(_finding(
                    "s3-encryption", addr, "high", "Bucket is not encrypted with KMS",
                    f"Bucket {a.get('bucket') or addr} has no aws:kms default encryption.",
                    {"HIPAA": "164.312(a)(2)(iv)", "SOC 2": "CC6.1", "ISO 27001": "A.8.24"},
                    "Add aws_s3_bucket_server_side_encryption_configuration using the PHI KMS key.", active,
                ))
            if "versioning_status" in a and a.get("versioning_status") != "Enabled":
                findings.append(_finding(
                    "s3-versioning", addr, "medium", "Bucket versioning is not enabled",
                    f"Bucket {a.get('bucket') or addr} cannot recover overwritten or deleted objects.",
                    {"HIPAA": "164.308(a)(7)(ii)(A)", "SOC 2": "A1.2", "ISO 27001": "A.8.13"},
                    "Add aws_s3_bucket_versioning with status = Enabled.", active,
                ))
        elif t == "aws_s3_bucket_public_access_block":
            bad = [k for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets") if a.get(k) is not True]
            if bad:
                findings.append(_finding(
                    "s3-public", addr, "high", "Bucket public access block is incomplete",
                    f"Flags not enabled: {', '.join(bad)}.",
                    {"HIPAA": "164.312(e)(1)", "SOC 2": "CC6.1", "ISO 27001": "A.8.24"},
                    "Set all four public access block flags to true.", active,
                ))
        elif t == "aws_s3_bucket_server_side_encryption_configuration":
            if a.get("sse_algorithm") != "aws:kms":
                findings.append(_finding(
                    "s3-encryption", addr, "high", "Bucket default encryption is not KMS",
                    f"sse_algorithm = {a.get('sse_algorithm')!r}; PHI buckets need aws:kms with a customer managed key.",
                    {"HIPAA": "164.312(a)(2)(iv)", "SOC 2": "CC6.1", "ISO 27001": "A.8.24"},
                    "Use sse_algorithm = aws:kms with the PHI KMS key.", active,
                ))
        elif t == "aws_s3_bucket_versioning":
            if a.get("status") != "Enabled":
                findings.append(_finding(
                    "s3-versioning", addr, "medium", "Bucket versioning is not enabled",
                    f"versioning status is {a.get('status')!r}.",
                    {"HIPAA": "164.308(a)(7)(ii)(A)", "SOC 2": "A1.2", "ISO 27001": "A.8.13"},
                    "Set versioning_configuration.status = Enabled.", active,
                ))
        elif t == "aws_kms_key":
            if a.get("enable_key_rotation") is not True:
                findings.append(_finding(
                    "kms-rotation", addr, "medium", "KMS key rotation is disabled",
                    "The PHI key would keep the same material indefinitely.",
                    {"HIPAA": "164.312(a)(2)(iv)", "SOC 2": "CC6.1", "ISO 27001": "A.8.24"},
                    "Set enable_key_rotation = true.", active,
                ))
        elif t == "aws_eks_cluster":
            if a.get("endpoint_public_access") is True:
                findings.append(_finding(
                    "eks-public-endpoint", addr, "medium", "EKS API endpoint is public",
                    "The cluster API is reachable from the internet in addition to or instead of the VPC.",
                    {"HIPAA": "164.312(e)(1)", "SOC 2": "CC6.6", "ISO 27001": "A.8.20"},
                    "Set endpoint_public_access = false and keep endpoint_private_access = true.", active,
                ))
            logs = a.get("enabled_cluster_log_types") or []
            missing = [x for x in ("api", "audit", "authenticator") if x not in logs]
            if missing:
                findings.append(_finding(
                    "eks-audit-logs", addr, "medium", "EKS control plane logging is incomplete",
                    f"Missing log types: {', '.join(missing)}.",
                    {"HIPAA": "164.312(b)", "SOC 2": "CC7.2", "ISO 27001": "A.8.15"},
                    "Enable api, audit and authenticator control plane logs.", active,
                ))
        elif t == "aws_iam_role_policy":
            policy = str(a.get("policy") or "")
            if re.search(r'"Action"\s*:\s*"\*"', policy) or re.search(r'"Resource"\s*:\s*"\*"', policy):
                findings.append(_finding(
                    "iam-wildcard", addr, "high", "IAM policy grants a wildcard action or resource",
                    "A wildcard breaks least privilege for the deployment role.",
                    {"HIPAA": "164.308(a)(4)", "SOC 2": "CC6.3", "ISO 27001": "A.5.15"},
                    "Scope Action and Resource to the exact EKS and ECR ARNs.", active,
                ))
        elif t == "aws_lb":
            if a.get("access_logs_enabled") is False:
                findings.append(_finding(
                    "lb-access-logs", addr, "medium", "Load balancer access logs are off",
                    "Requests to the imaging API are no longer written to the audit bucket.",
                    {"HIPAA": "164.312(b)", "SOC 2": "CC7.2", "ISO 27001": "A.8.15"},
                    "Set access_logs.enabled = true and point it at the log bucket.", active,
                ))
        elif t == "aws_flow_log":
            if a.get("traffic_type") != "ALL" or not a.get("log_destination"):
                findings.append(_finding(
                    "vpc-flow-logs", addr, "medium", "VPC flow logs are not capturing all traffic",
                    "traffic_type must be ALL with a log destination.",
                    {"HIPAA": "164.312(b)", "SOC 2": "CC7.2", "ISO 27001": "A.8.15"},
                    "Set traffic_type = ALL and keep a destination in the log archive.", active,
                ))
        elif t == "aws_cloudwatch_log_group":
            ret = a.get("retention_in_days")
            if isinstance(ret, (int, float)) and ret < 90:
                findings.append(_finding(
                    "log-retention", addr, "medium", "Audit log retention is under 90 days",
                    f"retention_in_days = {ret}.",
                    {"HIPAA": "164.312(b)", "SOC 2": "CC7.2", "ISO 27001": "A.8.15"},
                    "Keep at least 90 days hot and archive longer in the log bucket.", active,
                ))

    findings.sort(key=lambda f: (SEV_ORDER[f["severity"]], f["rule"], f["addr"]))
    by_framework = {}
    for fw in FRAMEWORKS:
        failed = [f for f in findings if fw in f["controls"]]
        by_framework[fw] = {"failed": len(failed), "high": sum(1 for f in failed if f["severity"] in ("high", "critical"))}
    blocking = [f for f in findings if f["severity"] in ("high", "critical")]
    return {
        "findings": findings, "passed": not blocking, "blocking": len(blocking),
        "by_framework": by_framework, "checked": len(resources),
    }
