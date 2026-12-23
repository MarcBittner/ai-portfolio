import re
from dataclasses import dataclass

from .terraform import Resource, TerraformError, block_span

BUCKET_ENCRYPTION = "aws_s3_bucket_server_side_encryption_configuration"
BUCKET_BLOCK = "aws_s3_bucket_public_access_block"
BLOCK_FLAGS = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")


@dataclass(frozen=True)
class Finding:
    rule: str
    control: str
    address: str
    title: str
    why: str
    fix: str

    @property
    def id(self) -> str:
        return f"{self.rule}:{self.address}"


def _blocks(value) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _refers_to(res: Resource, bucket: Resource) -> bool:
    return bucket.address in str(res.body.get("bucket", "")) or res.body.get("bucket") == bucket.body.get("bucket")


def evaluate(resources: dict[str, Resource], env: str) -> list[Finding]:
    out: list[Finding] = []

    def add(rule, control, res, title, why, fix):
        out.append(Finding(rule, control, res.address, title, why, fix))

    for res in resources.values():
        body = res.body
        if res.type == "aws_security_group":
            for ingress in _blocks(body.get("ingress")):
                world = {"0.0.0.0/0", "::/0"} & set(map(str, ingress.get("cidr_blocks", [])))
                if world and (ingress.get("from_port"), ingress.get("to_port")) != (443, 443):
                    add("open-port", "SC-7 boundary protection", res,
                        f"Port {ingress.get('from_port')} is open to the internet",
                        "Only HTTPS on 443 should be reachable from outside the network.",
                        "Limit the rule to the private network")
        elif res.type == "aws_db_instance":
            if body.get("storage_encrypted") is not True:
                add("db-unencrypted", "SC-28 data at rest", res, "Database storage is not encrypted",
                    "Claim records would sit on disk in the clear.", "Turn encryption on")
            if body.get("publicly_accessible") is True:
                add("db-public", "SC-7 boundary protection", res, "Database has a public address",
                    "A database should only answer inside the private network.", "Remove the public address")
            if env == "prod" and body.get("multi_az") is not True:
                add("db-single-az", "CP-10 recovery", res, "Production database runs in one zone",
                    "A single zone outage would take claim status offline.", "Run it in two zones")
            if env == "prod" and body.get("deletion_protection") is not True:
                add("db-deletable", "CP-9 backup", res, "Production database can be deleted",
                    "One wrong apply could remove it.", "Turn deletion protection on")
            days = body.get("backup_retention_period")
            if env == "prod" and not (isinstance(days, int) and days >= 7):
                add("db-backups", "CP-9 backup", res, "Production backups are kept under 7 days",
                    "A bad write found late could not be undone.", "Keep 14 days of backups")
        elif res.type == "aws_s3_bucket":
            if not any(r.type == BUCKET_ENCRYPTION and _refers_to(r, res) for r in resources.values()):
                add("bucket-unencrypted", "SC-28 data at rest", res, "Bucket has no encryption setting",
                    "Uploaded documents need a named encryption key.", "Add KMS encryption")
            blocked = any(r.type == BUCKET_BLOCK and _refers_to(r, res)
                          and all(r.body.get(f) is True for f in BLOCK_FLAGS) for r in resources.values())
            if not blocked:
                add("bucket-public", "AC-3 access enforcement", res, "Bucket can be made public",
                    "Without a full public access block one policy edit exposes documents.",
                    "Block all public access")
        elif res.type in ("aws_iam_role_policy", "aws_iam_policy"):
            policy = str(body.get("policy", ""))
            if re.search(r'"?(?:Action|Resource)"?\s*[=:]\s*(?:\[[^\]]*)?"(?:\*|[a-z0-9-]+:\*)"', policy):
                add("iam-wildcard", "AC-6 least privilege", res, "Policy grants a wildcard",
                    "The pipeline role should do only what a deploy needs.", "Name the actions and the cluster")
        elif res.type == "aws_eks_cluster":
            if any(v.get("endpoint_public_access") is not False for v in _blocks(body.get("vpc_config")) or [{}]):
                add("eks-public", "SC-7 boundary protection", res, "Kubernetes API is public",
                    "The cluster control endpoint should stay private.", "Make the endpoint private")
            if "audit" not in body.get("enabled_cluster_log_types", []):
                add("eks-no-audit", "AU-2 event logging", res, "Cluster audit log is off",
                    "Nobody could show who changed what.", "Turn audit logs on")
        elif res.type == "aws_lb_listener" and body.get("protocol") == "HTTP":
            add("plain-http", "SC-8 data in transit", res, "Listener accepts plain HTTP",
                "Sign-in and claim data must be encrypted in transit.", "Use HTTPS on 443")
    return out


def _set_attribute(block: str, name: str, value: str) -> str:
    line = re.compile(rf"^(\s*{name}\s*=\s*).*$", re.MULTILINE)
    if line.search(block):
        return line.sub(lambda m: m.group(1) + value, block, count=1)
    head, rest = block.split("\n", 1)
    return f"{head}\n  {name} = {value}\n{rest}"


SIMPLE_FIXES = {
    "db-unencrypted": [("storage_encrypted", "true")],
    "db-public": [("publicly_accessible", "false")],
    "db-single-az": [("multi_az", "true")],
    "db-deletable": [("deletion_protection", "true")],
    "db-backups": [("backup_retention_period", "14")],
    "eks-public": [("endpoint_public_access", "false")],
    "eks-no-audit": [("enabled_cluster_log_types", '["api", "audit", "authenticator"]')],
    "plain-http": [("protocol", '"HTTPS"'), ("port", "443")],
}


def apply_fix(text: str, finding_id: str) -> str:
    rule, _, address = finding_id.partition(":")
    start, end = block_span(text, address)
    block = text[start:end]
    name = address.split(".", 1)[1]
    if rule in SIMPLE_FIXES:
        for attribute, value in SIMPLE_FIXES[rule]:
            block = _set_attribute(block, attribute, value)
    elif rule == "open-port":
        def private(ingress):
            body = ingress.group(0)
            if re.search(r"from_port\s*=\s*443\b", body) and re.search(r"to_port\s*=\s*443\b", body):
                return body
            return re.sub(r'"(?:0\.0\.0\.0/0|::/0)"', '"10.20.0.0/16"', body)
        block = re.sub(r"ingress\s*\{[^{}]*\}", private, block)
    elif rule == "iam-wildcard":
        block = re.sub(r"(Action\s*=\s*)(\[[^\]]*\]|\"[^\"]*\")",
                       r'\1["eks:DescribeCluster", "ecr:PutImage"]', block)
        block = re.sub(r"(Resource\s*=\s*)(\[[^\]]*\]|\"[^\"]*\")",
                       r'\1"arn:aws:eks:us-east-1:000000000000:cluster/claims"', block)
    elif rule == "bucket-unencrypted":
        block += (f'\n\nresource "{BUCKET_ENCRYPTION}" "{name}" {{\n  bucket = aws_s3_bucket.{name}.id\n\n'
                  "  rule {\n    apply_server_side_encryption_by_default {\n"
                  '      sse_algorithm = "aws:kms"\n    }\n  }\n}')
    elif rule == "bucket-public":
        flags = "".join(f"  {flag} = true\n" for flag in BLOCK_FLAGS)
        existing = re.search(rf'resource\s+"{BUCKET_BLOCK}"\s+"{re.escape(name)}"', text)
        if existing:
            a, b = block_span(text, f"{BUCKET_BLOCK}.{name}")
            fixed = text[a:b]
            for flag in BLOCK_FLAGS:
                fixed = _set_attribute(fixed, flag, "true")
            return text[:a] + fixed + text[b:]
        block += f'\n\nresource "{BUCKET_BLOCK}" "{name}" {{\n  bucket = aws_s3_bucket.{name}.id\n{flags}}}'
    else:
        raise TerraformError(f"No automatic fix for {rule}")
    return text[:start] + block + text[end:]
