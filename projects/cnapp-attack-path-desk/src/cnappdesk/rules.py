"""CSPM checks. Each rule maps to a CIS AWS Foundations control and a CISSP domain."""

from dataclasses import asdict, dataclass

SEVERITY_WEIGHT = {"critical": 10, "high": 6, "medium": 3, "low": 1}
ADMIN_PORTS = {22, 3389}


@dataclass(frozen=True)
class Finding:
    rule: str
    resource: str
    account: str
    severity: str
    title: str
    cis: str
    cissp_domain: str
    fix_terraform: str

    def as_dict(self) -> dict:
        return asdict(self)


def _f(rule, r, sev, title, cis, domain, fix):
    return Finding(rule, r["id"], r["account"], sev, title, cis, domain, fix)


def check_resource(r: dict) -> list[Finding]:
    out: list[Finding] = []
    t = r["type"]
    phi = r.get("data") == "phi"
    if t == "s3_bucket":
        if r.get("public"):
            out.append(_f("S3_PUBLIC", r, "critical" if phi else "high",
                          f"Bucket {r['id']} is publicly readable", "CIS 2.1.4",
                          "Domain 3: Security Architecture",
                          f'resource "aws_s3_bucket_public_access_block" "{r["id"]}" {{\n'
                          f'  bucket = "{r["id"]}"\n  block_public_acls = true\n'
                          "  block_public_policy = true\n  ignore_public_acls = true\n"
                          "  restrict_public_buckets = true\n}"))
        if not r.get("encrypted"):
            out.append(_f("S3_UNENCRYPTED", r, "high" if phi else "medium",
                          f"Bucket {r['id']} has no default encryption", "CIS 2.1.1",
                          "Domain 2: Asset Security",
                          f'resource "aws_s3_bucket_server_side_encryption_configuration" '
                          f'"{r["id"]}" {{\n  bucket = "{r["id"]}"\n  rule {{\n'
                          "    apply_server_side_encryption_by_default {\n"
                          '      sse_algorithm = "aws:kms"\n    }\n  }\n}'))
    elif t == "rds_instance":
        if r.get("publicly_accessible"):
            out.append(_f("RDS_PUBLIC", r, "critical" if phi else "high",
                          f"Database {r['id']} is reachable from the internet", "CIS 2.3.3",
                          "Domain 4: Communication and Network Security",
                          f'resource "aws_db_instance" "{r["id"]}" {{\n'
                          "  publicly_accessible = false\n}"))
        if not r.get("encrypted"):
            out.append(_f("RDS_UNENCRYPTED", r, "medium",
                          f"Database {r['id']} storage is not encrypted", "CIS 2.3.1",
                          "Domain 2: Asset Security",
                          f'resource "aws_db_instance" "{r["id"]}" {{\n'
                          "  storage_encrypted = true\n}"))
    elif t == "security_group":
        for rule in r.get("ingress", []):
            if rule["cidr"] == "0.0.0.0/0" and rule["port"] in ADMIN_PORTS:
                out.append(_f("SG_OPEN_ADMIN", r, "high",
                              f"{r['id']} exposes admin port {rule['port']} to the internet",
                              "CIS 5.2", "Domain 4: Communication and Network Security",
                              f'resource "aws_security_group_rule" "{r["id"]}_{rule["port"]}" '
                              f'{{\n  security_group_id = "{r["id"]}"\n  type = "ingress"\n'
                              f'  from_port = {rule["port"]}\n  to_port = {rule["port"]}\n'
                              '  protocol = "tcp"\n  cidr_blocks = ["10.0.0.0/8"]\n}'))
    elif t == "ec2_instance":
        if not r.get("imdsv2_required"):
            out.append(_f("EC2_IMDSV1", r, "medium",
                          f"{r['id']} still answers metadata requests without a session token",
                          "CIS 5.6", "Domain 3: Security Architecture",
                          f'resource "aws_instance" "{r["id"]}" {{\n  metadata_options {{\n'
                          '    http_tokens = "required"\n  }\n}'))
    elif t == "iam_role":
        for s in r.get("allows", []):
            if "*" in s["actions"] and "*" in s["resources"]:
                out.append(_f("IAM_ADMIN", r, "high",
                              f"Role {r['id']} grants every action on every resource",
                              "CIS 1.16", "Domain 5: Identity and Access Management",
                              f'data "aws_iam_policy_document" "{r["id"]}" {{\n  statement {{\n'
                              '    actions   = ["s3:GetObject"]\n'
                              '    resources = ["arn:aws:s3:::<named-bucket>/*"]\n  }\n}'))
    return out


def check_account(a: dict) -> list[Finding]:
    out = []
    base = {"id": a["id"], "account": a["id"]}
    if not a.get("cloudtrail_all_regions"):
        out.append(_f("TRAIL_PARTIAL", base, "medium",
                      f"Account {a['name']} does not log API calls in every region",
                      "CIS 3.1", "Domain 7: Security Operations",
                      'resource "aws_cloudtrail" "main" {\n  is_multi_region_trail = true\n}'))
    if not a.get("root_mfa"):
        out.append(_f("ROOT_NO_MFA", base, "critical",
                      f"Root user of {a['name']} has no MFA", "CIS 1.5",
                      "Domain 5: Identity and Access Management",
                      "# enforce a hardware MFA on the root user; no Terraform resource exists"))
    return out


def scan(inv: dict) -> list[Finding]:
    found: list[Finding] = []
    for a in inv["accounts"]:
        found += check_account(a)
    for r in inv["resources"]:
        found += check_resource(r)
    return found


def posture_score(findings: list[Finding]) -> int:
    penalty = sum(SEVERITY_WEIGHT[f.severity] for f in findings)
    return max(0, 100 - penalty)
