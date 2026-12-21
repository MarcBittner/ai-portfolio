"""Control checks and synthetic AWS account snapshots. All data is invented for the demo."""

CHECKS = [
    {"id": "A01", "service": "IAM", "rtype": "iam_account", "field": "root_mfa", "op": "eq", "value": True, "sev": "high",
     "nist": ["IA-2(1)"], "title": "Root account has MFA", "rule": "root-account-mfa-enabled", "owner": "Cloud platform"},
    {"id": "A02", "service": "IAM", "rtype": "iam_user", "field": "mfa", "op": "eq", "value": True, "sev": "high",
     "nist": ["IA-2"], "title": "Console users have MFA", "rule": "iam-user-mfa-enabled", "owner": "Cloud platform"},
    {"id": "A03", "service": "IAM", "rtype": "iam_policy", "field": "wildcard_admin", "op": "eq", "value": False, "sev": "high",
     "nist": ["AC-6"], "title": "No policy grants * on *", "rule": "iam-policy-no-statements-with-admin-access", "owner": "Cloud platform"},
    {"id": "A04", "service": "IAM", "rtype": "iam_user", "field": "key_age_days", "op": "le", "value": 90, "sev": "moderate",
     "nist": ["IA-5(1)"], "title": "Access keys rotated within 90 days", "rule": "access-keys-rotated", "owner": "Cloud platform"},
    {"id": "A05", "service": "S3", "rtype": "s3_bucket", "field": "public_block", "op": "eq", "value": True, "sev": "high",
     "nist": ["AC-3", "SC-7"], "title": "Bucket blocks public access", "rule": "s3-bucket-level-public-access-prohibited", "owner": "Data engineering"},
    {"id": "A06", "service": "S3", "rtype": "s3_bucket", "field": "sse", "op": "eq", "value": "aws:kms", "sev": "moderate",
     "nist": ["SC-28"], "title": "Bucket encrypted with a KMS key", "rule": "s3-default-encryption-kms", "owner": "Data engineering"},
    {"id": "A07", "service": "VPC", "rtype": "security_group", "field": "open_admin_ports", "op": "eq", "value": False, "sev": "high",
     "nist": ["SC-7"], "title": "No admin port open to 0.0.0.0/0", "rule": "restricted-ssh", "owner": "Network engineering"},
    {"id": "A08", "service": "VPC", "rtype": "vpc", "field": "flow_logs", "op": "eq", "value": True, "sev": "moderate",
     "nist": ["AU-12"], "title": "VPC flow logs enabled", "rule": "vpc-flow-logs-enabled", "owner": "Network engineering"},
    {"id": "A09", "service": "EKS", "rtype": "eks_cluster", "field": "audit_logs", "op": "eq", "value": True, "sev": "moderate",
     "nist": ["AU-2"], "title": "Cluster audit logging on", "rule": "eks-cluster-logging-enabled", "owner": "Platform engineering"},
    {"id": "A10", "service": "EKS", "rtype": "eks_cluster", "field": "public_endpoint", "op": "eq", "value": False, "sev": "moderate",
     "nist": ["AC-17"], "title": "API endpoint is private", "rule": "eks-endpoint-no-public-access", "owner": "Platform engineering"},
    {"id": "A11", "service": "Security Hub", "rtype": "securityhub", "field": "nist_standard", "op": "eq", "value": True, "sev": "moderate",
     "nist": ["CA-7"], "title": "Security Hub runs the NIST 800-53 standard", "rule": "securityhub-enabled", "owner": "Security"},
    {"id": "A12", "service": "Config", "rtype": "config_recorder", "field": "all_resources", "op": "eq", "value": True, "sev": "moderate",
     "nist": ["CM-8", "CM-6"], "title": "Config records all resource types", "rule": "config-enabled-all-resources", "owner": "Security"},
    {"id": "A13", "service": "Inspector", "rtype": "ec2_instance", "field": "critical_open_days", "op": "le", "value": 30, "sev": "high",
     "nist": ["RA-5", "SI-2"], "title": "No critical finding open past 30 days", "rule": "inspector-critical-sla", "owner": "Platform engineering"},
    {"id": "A14", "service": "Systems Manager", "rtype": "ec2_instance", "field": "patch_compliant", "op": "eq", "value": True, "sev": "moderate",
     "nist": ["SI-2"], "title": "Instance is patch compliant", "rule": "ec2-managedinstance-patch-compliance-status-check", "owner": "Platform engineering"},
    {"id": "A15", "service": "CloudTrail", "rtype": "cloudtrail", "field": "validation", "op": "eq", "value": True, "sev": "moderate",
     "nist": ["AU-9"], "title": "Trail has log file validation", "rule": "cloud-trail-log-file-validation-enabled", "owner": "Security"},
]
BY_ID = {c["id"]: c for c in CHECKS}

CONTROL_TEXT = {
    "IA-2": "Users are uniquely identified and authenticated with multi-factor authentication.",
    "IA-2(1)": "Privileged accounts require multi-factor authentication.",
    "IA-5(1)": "Authenticators are managed and rotated on a fixed schedule.",
    "AC-3": "Access to data stores is enforced and not open to the public.",
    "AC-6": "Roles follow least privilege.",
    "AC-17": "Remote access paths are restricted and monitored.",
    "AU-2": "Auditable events are defined and logged.",
    "AU-9": "Audit records are protected against tampering.",
    "AU-12": "Audit records are generated for network and platform activity.",
    "CA-7": "Controls are monitored continuously and findings are reported.",
    "CM-6": "Configuration is recorded and checked against settings.",
    "CM-8": "A system inventory is kept current.",
    "RA-5": "Vulnerabilities are scanned and remediated within set times.",
    "SC-7": "The boundary is protected and traffic is restricted.",
    "SC-28": "Data at rest is encrypted.",
    "SI-2": "Flaws are identified and patched in set times.",
}
SLA_DAYS = {"high": 30, "moderate": 90, "low": 180}


def _ok_base():
    return {
        "iam_account": [("root", {"root_mfa": True})],
        "iam_user": [("user/deploy-bot", {"mfa": True, "key_age_days": 41}), ("user/analyst-1", {"mfa": True, "key_age_days": 12})],
        "iam_policy": [("policy/app-deploy", {"wildcard_admin": False}), ("policy/readonly-audit", {"wildcard_admin": False})],
        "s3_bucket": [("s3://claims-export", {"public_block": True, "sse": "aws:kms", "data": "PII"}),
                      ("s3://build-artifacts", {"public_block": True, "sse": "aws:kms", "data": "none"})],
        "security_group": [("sg/app-tier", {"open_admin_ports": False}), ("sg/bastion", {"open_admin_ports": False})],
        "vpc": [("vpc/prod", {"flow_logs": True})],
        "eks_cluster": [("eks/portal", {"audit_logs": True, "public_endpoint": False})],
        "securityhub": [("securityhub/us-east-1", {"nist_standard": True})],
        "config_recorder": [("config/us-east-1", {"all_resources": True})],
        "ec2_instance": [("i-0a1/app-1", {"critical_open_days": 0, "patch_compliant": True}),
                         ("i-0b2/app-2", {"critical_open_days": 3, "patch_compliant": True})],
        "cloudtrail": [("trail/org-main", {"validation": True})],
    }


def _snap(overrides):
    base = _ok_base()
    for rtype, rid, fields in overrides:
        rows = base[rtype]
        for i, (name, f) in enumerate(rows):
            if name == rid:
                rows[i] = (name, {**f, **fields})
                break
        else:
            rows.append((rid, fields))
    return [{"rtype": t, "id": n, "fields": f} for t, rows in base.items() for n, f in rows]


SNAPSHOTS = {
    "current": {
        "label": "Claims portal account, as found",
        "blurb": "Production AWS account of a benefits-claims portal, read from Security Hub and Config exports before a hardening sprint.",
        "resources": _snap([
            ("iam_user", "user/deploy-bot", {"mfa": False, "key_age_days": 212}),
            ("iam_policy", "policy/legacy-ops", {"wildcard_admin": True}),
            ("s3_bucket", "s3://claims-export", {"public_block": False, "sse": "aws:s3"}),
            ("security_group", "sg/bastion", {"open_admin_ports": True}),
            ("vpc", "vpc/prod", {"flow_logs": False}),
            ("eks_cluster", "eks/portal", {"audit_logs": False, "public_endpoint": True}),
            ("securityhub", "securityhub/us-east-1", {"nist_standard": False}),
            ("ec2_instance", "i-0b2/app-2", {"critical_open_days": 47, "patch_compliant": False}),
            ("cloudtrail", "trail/org-main", {"validation": False}),
        ]),
    },
    "hardened": {
        "label": "Claims portal account, after the sprint",
        "blurb": "Same account after fixes: one moderate item stays open with a scheduled date, so the package ships with a POA&M.",
        "resources": _snap([
            ("eks_cluster", "eks/portal", {"public_endpoint": True}),
        ]),
    },
    "pr": {
        "label": "Pull request: Terraform plan for a reporting service",
        "blurb": "Resources a plan would create, scanned before merge. The gate decides, not a reviewer reading a diff.",
        "resources": _snap([
            ("s3_bucket", "s3://report-drop", {"public_block": False, "sse": "aws:kms", "data": "PII"}),
            ("security_group", "sg/report-ssh", {"open_admin_ports": True}),
            ("iam_policy", "policy/report-role", {"wildcard_admin": True}),
        ]),
    },
}
