"""Synthetic plans and their labelled answer keys.

Plans are built in the `terraform show -json` shape. Answer keys are written by hand,
independently of the rule code, so the eval can fail.
"""

from __future__ import annotations

import json

AWS = "registry.terraform.io/hashicorp/aws"
AZ = "registry.terraform.io/hashicorp/azurerm"


class _Builder:
    def __init__(self):
        self.changes, self.config = [], []

    def add(self, rtype, name, after, refs=(), actions=("create",)):
        addr = f"{rtype}.{name}"
        before = None if actions == ("create",) else after
        self.changes.append({
            "address": addr, "type": rtype, "name": name,
            "provider_name": AZ if rtype.startswith("azurerm_") else AWS,
            "change": {"actions": list(actions), "before": before,
                       "after": None if actions == ("delete",) else after}})
        self.config.append({"address": addr, "type": rtype, "name": name,
                            "expressions": {f"ref_{i}": {"references": [r + ".id", r]}
                                            for i, r in enumerate(refs)}})
        return self

    def doc(self):
        return {"format_version": "1.2", "terraform_version": "1.9.8",
                "resource_changes": self.changes,
                "configuration": {"root_module": {"resources": self.config}}}


def _pab(**over):
    return {"block_public_acls": True, "block_public_policy": True,
            "ignore_public_acls": True, "restrict_public_buckets": True, **over}


def _policy(action, resource):
    return json.dumps({"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Action": action, "Resource": resource}]}, sort_keys=True)


def _sg(ports, cidrs, v6=()):
    return {"description": "managed", "vpc_id": "vpc-0a1", "egress": [],
            "ingress": [{"from_port": lo, "to_port": hi, "protocol": "tcp",
                         "cidr_blocks": list(cidrs), "ipv6_cidr_blocks": list(v6)}
                        for lo, hi in ports]}


def _log_bucket(suffix):
    return {"bucket": f"clinic-logs-{suffix}", "force_destroy": False,
            "tags": {"Name": f"logs-{suffix}", "data_class": "internal", "owner": "platform"}}


def main_plan() -> dict:
    b = _Builder()
    b.add("aws_vpc", "main", {"cidr_block": "10.20.0.0/16"})
    b.add("aws_subnet", "private", {"cidr_block": "10.20.1.0/24"}, ["aws_vpc.main"])
    b.add("aws_security_group", "bastion", _sg([(22, 22)], ["0.0.0.0/0"]), ["aws_vpc.main"])
    b.add("aws_security_group", "web", _sg([(443, 443)], ["0.0.0.0/0"]), ["aws_vpc.main"])
    b.add("aws_db_instance", "patients",
          {"identifier": "patients-prod", "engine": "postgres", "instance_class": "db.m6g.large",
           "storage_encrypted": False, "multi_az": True, "deletion_protection": True},
          ["aws_subnet.private"])
    b.add("aws_instance", "app", {"instance_type": "m6g.large", "ami": "ami-0abc"},
          ["aws_subnet.private", "aws_security_group.web", "aws_db_instance.patients"])
    b.add("aws_instance", "worker", {"instance_type": "m6g.medium", "ami": "ami-0abc"},
          ["aws_subnet.private", "aws_db_instance.patients"])
    b.add("aws_ssm_parameter", "db_endpoint", {"name": "/prod/db/endpoint", "type": "String"},
          ["aws_db_instance.patients"])
    b.add("aws_s3_bucket", "exports", {"bucket": "claims-exports", "force_destroy": False,
                                       "tags": {"Name": "exports", "data_class": "phi"}})
    b.add("aws_s3_bucket_public_access_block", "exports",
          _pab(block_public_acls=False, restrict_public_buckets=False), ["aws_s3_bucket.exports"])
    b.add("aws_s3_bucket", "archive", {"bucket": "claims-archive", "force_destroy": False,
                                       "tags": {"Name": "archive", "data_class": "phi"}})
    b.add("aws_s3_bucket_public_access_block", "archive", _pab(), ["aws_s3_bucket.archive"])
    for suffix in ("app", "audit", "billing"):
        b.add("aws_s3_bucket", f"logs_{suffix}", _log_bucket(suffix))
    b.add("aws_iam_policy", "deploy", {"name": "deploy", "policy": _policy("*", "*")})
    b.add("aws_iam_policy", "read_only", {"name": "read-only",
                                          "policy": _policy(["ec2:Describe*"], "*")})
    b.add("aws_iam_role", "deploy", {"name": "deploy-role"})
    b.add("aws_iam_role_policy_attachment", "deploy", {"role": "deploy-role"},
          ["aws_iam_role.deploy", "aws_iam_policy.deploy"])
    b.add("azurerm_resource_group", "main", {"name": "rg-platform", "location": "eastus2"})
    b.add("azurerm_storage_account", "claims",
          {"name": "stclaimsprod", "account_tier": "Standard", "min_tls_version": "TLS1_2",
           "allow_nested_items_to_be_public": True}, ["azurerm_resource_group.main"])
    b.add("azurerm_storage_account", "audit",
          {"name": "stauditprod", "account_tier": "Standard", "min_tls_version": "TLS1_2",
           "allow_nested_items_to_be_public": False}, ["azurerm_resource_group.main"])
    b.add("azurerm_virtual_network", "main", {"name": "vnet-platform", "address_space": ["10.30.0.0/16"]},
          ["azurerm_resource_group.main"])
    return b.doc()


def clean_plan() -> dict:
    b = _Builder()
    b.add("aws_vpc", "main", {"cidr_block": "10.40.0.0/16"})
    b.add("aws_security_group", "ssh_internal", _sg([(22, 22)], ["10.0.0.0/8"]), ["aws_vpc.main"])
    b.add("aws_security_group", "https_public", _sg([(443, 443)], ["0.0.0.0/0"], ["::/0"]),
          ["aws_vpc.main"])
    b.add("aws_s3_bucket_public_access_block", "data", _pab())
    b.add("aws_iam_policy", "describe", {"name": "describe", "policy": _policy(["ec2:Describe*"], "*")})
    b.add("aws_iam_policy", "scoped", {"name": "scoped", "policy": _policy("*", ["arn:aws:s3:::x/*"])})
    b.add("aws_db_instance", "reports", {"identifier": "reports", "storage_encrypted": True})
    b.add("azurerm_storage_account", "logs", {"name": "stlogs", "allow_nested_items_to_be_public": False})
    return b.doc()


def tricky_plan() -> dict:
    b = _Builder()
    b.add("aws_vpc", "main", {"cidr_block": "10.50.0.0/16"})
    b.add("aws_security_group", "rdp", _sg([(3389, 3389)], ["192.0.2.0/24"], ["::/0"]),
          ["aws_vpc.main"], actions=("update",))
    b.add("aws_security_group", "wide", _sg([(0, 65535)], ["0.0.0.0/0"]), ["aws_vpc.main"])
    b.add("aws_security_group", "retired", _sg([(22, 22)], ["0.0.0.0/0"]), ["aws_vpc.main"],
          actions=("delete",))
    b.add("aws_security_group", "replaced", _sg([(22, 22)], ["10.1.0.0/16"]), ["aws_vpc.main"],
          actions=("delete", "create"))
    b.add("aws_iam_policy", "mixed", {"name": "mixed", "policy": _policy(["s3:GetObject", "*"], ["*"])})
    b.add("aws_iam_policy", "deny_all", {"name": "deny", "policy": json.dumps(
        {"Version": "2012-10-17", "Statement": [{"Effect": "Deny", "Action": "*", "Resource": "*"}]})})
    b.add("aws_db_instance", "legacy", {"identifier": "legacy"})
    b.add("aws_s3_bucket_public_access_block", "partial", _pab(ignore_public_acls=False))
    b.add("azurerm_storage_account", "open", {"name": "stopen", "allow_nested_items_to_be_public": True})
    b.add("azurerm_storage_account", "unset", {"name": "stunset"})
    return b.doc()


SAMPLES = {"main": main_plan, "clean": clean_plan, "holdout": tricky_plan}

KEYS: dict[str, set[tuple[str, str]]] = {
    "main": {
        ("AWS-S3-001", "aws_s3_bucket_public_access_block.exports"),
        ("AWS-IAM-001", "aws_iam_policy.deploy"),
        ("AWS-NET-001", "aws_security_group.bastion"),
        ("AZ-STG-001", "azurerm_storage_account.claims"),
        ("AWS-RDS-001", "aws_db_instance.patients"),
    },
    "clean": set(),
    "holdout": {
        ("AWS-NET-001", "aws_security_group.rdp"),
        ("AWS-NET-001", "aws_security_group.wide"),
        ("AWS-IAM-001", "aws_iam_policy.mixed"),
        ("AWS-RDS-001", "aws_db_instance.legacy"),
        ("AWS-S3-001", "aws_s3_bucket_public_access_block.partial"),
        ("AZ-STG-001", "azurerm_storage_account.open"),
    },
}

BLOCKED_KEY: dict[str, set[str]] = {
    "main": {"AWS-RDS-001:aws_db_instance.patients"},
    "clean": set(),
    "holdout": set(),
}

COMPOSE_KEY = {"main": {"aws_s3_bucket"}, "clean": set(), "holdout": set()}
