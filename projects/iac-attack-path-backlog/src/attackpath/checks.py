"""Checks mapped to CIS AWS Foundations Benchmark v3.0.0, each with its detection and its fix."""

from __future__ import annotations

from dataclasses import dataclass

from .graph import block_public_access, bucket_is_public
from .hcl import Block
from .repo import ADMIN_PORTS, DB_PORTS, Repo, as_list


@dataclass(frozen=True)
class Rule:
    title: str
    cis: str  # empty: not a CIS control
    severity: str
    stride: str
    effort: str
    detect: str
    fix: str


RULES = {
    "admin-port": Rule("Remote admin port open to the internet", "5.2", "high", "Spoofing", "S",
                       "VPC flow logs: accepted traffic to 22/3389 from outside the corporate range",
                       "Remove the 0.0.0.0/0 admin rule; use Session Manager"),
    "imdsv1": Rule("Instance metadata allows IMDSv1", "5.6", "high", "Elevation of privilege", "S",
                   "GuardDuty InstanceCredentialExfiltration; role used from an unknown IP",
                   "Set metadata_options http_tokens = \"required\""),
    "wildcard-iam": Rule("Role policy grants access to every resource", "1.16", "high", "Elevation of privilege", "M",
                         "CloudTrail data events: GetObject/GetSecretValue on resources the service never used",
                         "Scope Resource to the one bucket or secret the workload needs"),
    "public-bucket": Rule("Bucket is readable by anyone", "2.1.4", "critical", "Information disclosure", "S",
                          "CloudTrail data events: anonymous ListObjects or GetObject",
                          "Add a public access block with all four flags and drop the public ACL"),
    "no-bpa": Rule("Bucket has no public access block", "2.1.4", "medium", "Information disclosure", "S",
                   "AWS Config s3-bucket-level-public-access-prohibited",
                   "Add a public access block with all four flags"),
    "public-db": Rule("Database is publicly accessible", "2.3.3", "critical", "Information disclosure", "M",
                      "RDS logs: connection attempts from addresses outside the VPC", "Set publicly_accessible = false"),
    "open-db-port": Rule("Database port open to the internet", "", "high", "Spoofing", "S",
                         "VPC flow logs: traffic to 5432/3306 from outside the VPC", "Allow only the application security group"),
    "db-unencrypted": Rule("Database storage is not encrypted", "2.3.1", "medium", "Information disclosure", "L",
                           "AWS Config rds-storage-encrypted", "Set storage_encrypted = true (needs a snapshot restore)"),
    "open-url": Rule("Function URL needs no authentication", "", "high", "Spoofing", "M",
                     "Function logs: request rate and prompt-injection phrases per source",
                     "Set authorization_type = \"AWS_IAM\" and put the app's session check in front"),
    "plain-secret": Rule("Database password in workload configuration", "", "high", "Information disclosure", "M",
                         "CloudTrail: GetFunctionConfiguration or DescribeInstanceAttribute by an unusual principal",
                         "Move the password to Secrets Manager and read it at run time"),
    "no-kms-rotation": Rule("Customer KMS key is not rotated", "3.6", "low", "Tampering", "S",
                            "AWS Config cmk-backing-key-rotation-enabled", "Set enable_key_rotation = true"),
    "trail": Rule("CloudTrail is not multi-region with log validation", "3.1", "medium", "Repudiation", "S",
                  "Alert on StopLogging, DeleteTrail and UpdateTrail",
                  "Set is_multi_region_trail and enable_log_file_validation = true"),
}


@dataclass(frozen=True)
class Finding:
    rule: str
    address: str

    @property
    def key(self) -> str:
        return f"{self.rule}:{self.address}"


def _wildcard_policy(repo: Repo, policy: str) -> bool:
    for role in repo.refs(repo.resources[policy].attrs.get("role")):
        for address, statement in repo.statements(role):
            if address == policy and any(v == "*" for v in as_list(statement.get("Resource", []))):
                return True
    return False


def findings(repo: Repo) -> list[Finding]:
    out: list[Finding] = []
    db_groups = {g for a, _ in repo.of("aws_db_instance") for g in repo.groups_of(a)}
    for address, block in repo.resources.items():
        type_, attrs = block.labels[0], block.attrs
        hit: list[str] = []
        if type_ == "aws_security_group":
            if repo.open_ports(address, ADMIN_PORTS):
                hit.append("admin-port")
            if address in db_groups and repo.open_ports(address, DB_PORTS):
                hit.append("open-db-port")
        elif type_ == "aws_instance":
            options = block.child("metadata_options")
            if not options or options.attrs.get("http_tokens") != "required":
                hit.append("imdsv1")
            if repo.db_passwords(address):
                hit.append("plain-secret")
        elif type_ == "aws_lambda_function" and repo.db_passwords(address):
            hit.append("plain-secret")
        elif type_ == "aws_iam_role_policy" and _wildcard_policy(repo, address):
            hit.append("wildcard-iam")
        elif type_ == "aws_s3_bucket":
            if bucket_is_public(repo, address):
                hit.append("public-bucket")
            elif not block_public_access(repo, address):
                hit.append("no-bpa")
        elif type_ == "aws_db_instance":
            if attrs.get("publicly_accessible") is True:
                hit.append("public-db")
            if attrs.get("storage_encrypted") is not True:
                hit.append("db-unencrypted")
        elif type_ == "aws_kms_key" and attrs.get("enable_key_rotation") is not True:
            hit.append("no-kms-rotation")
        elif type_ == "aws_cloudtrail" and not (
                attrs.get("is_multi_region_trail") is True and attrs.get("enable_log_file_validation") is True):
            hit.append("trail")
        out += [Finding(rule, address) for rule in hit]
    for _, block in repo.of("aws_lambda_function_url"):
        if block.attrs.get("authorization_type") == "NONE":
            out += [Finding("open-url", fn) for fn in repo.refs(block.attrs.get("function_name"))]
    return out


def apply_fix(repo: Repo, finding: Finding) -> list[str]:
    """Change the parsed model the way the fix would, and return the diff lines. Nothing leaves memory."""
    block = repo.resources[finding.address]
    diff: list[str] = []

    def put(target: Block, name: str, value) -> None:
        old = target.attrs.get(name)
        if old is not None:
            diff.append(f"- {name} = {_show(old)}")
        target.attrs[name] = value
        diff.append(f"+ {name} = {_show(value)}")

    def add_block(type_: str) -> Block:
        sub = block.child(type_)
        if not sub:
            sub = Block(type_, [])
            block.blocks.append(sub)
            diff.append(f"+ {type_} {{ }}")
        return sub

    rule = finding.rule
    if rule in ("admin-port", "open-db-port"):
        for ingress in block.children("ingress"):
            cidrs = ingress.attrs.get("cidr_blocks") or []
            if "0.0.0.0/0" not in cidrs:
                continue
            low, high = ingress.attrs.get("from_port", 0), ingress.attrs.get("to_port", 65535)
            ports = ADMIN_PORTS if rule == "admin-port" else DB_PORTS
            if str(ingress.attrs.get("protocol")) == "-1" or any(low <= p <= high for p in ports):
                put(ingress, "cidr_blocks", [c for c in cidrs if c != "0.0.0.0/0"])
    elif rule == "imdsv1":
        put(add_block("metadata_options"), "http_tokens", "required")
    elif rule == "wildcard-iam":
        policy = block.attrs["policy"]
        if isinstance(policy, str):
            diff.append("# JSON string policy: scope Resource by hand")
        else:
            for statement in policy.get("Statement", []):
                if any(v == "*" for v in as_list(statement.get("Resource", []))):
                    actions = ", ".join(map(str, as_list(statement.get("Action", []))))
                    statement["Resource"] = []
                    diff.append(f"- Resource = \"*\"   # {actions}")
                    diff.append("+ Resource = [<only the ARNs this workload needs; none are sensitive stores>]")
    elif rule in ("public-bucket", "no-bpa"):
        name = finding.address.split(".")[1]
        flags = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")
        attrs = {"bucket": f"{finding.address}.id", **{f: True for f in flags}}
        fixed = f"aws_s3_bucket_public_access_block.{name}_fix"
        repo.resources[fixed] = Block("resource", fixed.split("."), attrs=attrs)
        diff.append(f"+ resource \"aws_s3_bucket_public_access_block\" \"{name}_fix\" {{ all four flags = true }}")
    elif rule == "public-db":
        put(block, "publicly_accessible", False)
    elif rule == "db-unencrypted":
        put(block, "storage_encrypted", True)
    elif rule == "open-url":
        for _, url in repo.of("aws_lambda_function_url"):
            if finding.address in repo.refs(url.attrs.get("function_name")):
                put(url, "authorization_type", "AWS_IAM")
    elif rule == "plain-secret":
        env = block.child("environment")
        if env:
            variables = env.attrs["variables"]
            for key, value in list(variables.items()):
                if "password" in str(value):
                    del variables[key]
                    diff.append(f"- {key} = {_show(value)}")
            diff.append("+ DB_SECRET_NAME = \"<read from Secrets Manager at run time>\"")
        else:
            put(block, "user_data", "# fetch the secret at boot")
    elif rule == "no-kms-rotation":
        put(block, "enable_key_rotation", True)
    elif rule == "trail":
        put(block, "is_multi_region_trail", True)
        put(block, "enable_log_file_validation", True)
    return diff


def _show(value) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    return f'"{value}"' if type(value) is str else str(value)
