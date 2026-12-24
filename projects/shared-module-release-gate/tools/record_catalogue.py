"""Asks the real AWS provider what changing or dropping each attribute does, and writes catalogue.json.

Usage: TF_CLI_CONFIG_FILE=<filesystem mirror config> python tools/record_catalogue.py /path/to/terraform

One resource per attribute is written to a state file with an old value, then planned once with a new
value and once with the attribute left out. Nothing is refreshed, so no cloud account is needed.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ARN = "arn:aws:kms:eu-west-1:111122223333:key/%s"
K1, K2 = ARN % "11111111-1111-1111-1111-111111111111", ARN % "22222222-2222-2222-2222-222222222222"
ROLE = json.dumps({"Version": "2012-10-17", "Statement": [
    {"Action": "sts:AssumeRole", "Effect": "Allow", "Principal": {"Service": "ec2.amazonaws.com"}}]})
RULE = {"from_port": 5432, "to_port": 5432, "protocol": "tcp", "cidr_blocks": ["10.0.0.0/16"], "description": "",
        "ipv6_cidr_blocks": [], "prefix_list_ids": [], "security_groups": [], "self": False}

# type: (attributes every instance needs, {attribute: (old value, new value)})
TYPES = {
    "aws_db_instance": (
        {"instance_class": "db.t4g.medium", "engine": "postgres", "allocated_storage": 50},
        {
            "identifier": ("a-one", "a-two"), "allocated_storage": (50, 100), "instance_class":
            ("db.t4g.medium", "db.m7g.large"), "engine": ("postgres", "mysql"), "engine_version": ("16", "17"),
            "storage_encrypted": (False, True), "kms_key_id": (K1, K2), "db_name": ("one", "two"),
            "username": ("one", "two"), "availability_zone": ("eu-west-1a", "eu-west-1b"),
            "db_subnet_group_name": ("one", "two"), "vpc_security_group_ids": (["sg-1"], ["sg-2"]),
            "multi_az": (True, False), "storage_type": ("gp2", "gp3"), "deletion_protection": (True, False),
            "skip_final_snapshot": (True, False), "final_snapshot_identifier": ("one", "two"),
            "backup_retention_period": (7, 14), "parameter_group_name": ("one", "two"), "port": (5433, 5434),
            "publicly_accessible": (True, False), "replicate_source_db": ("one", "two"),
            "manage_master_user_password": (True, None), "apply_immediately": (True, False),
            "performance_insights_enabled": (True, False), "copy_tags_to_snapshot": (True, False),
            "auto_minor_version_upgrade": (False, True), "snapshot_identifier": ("one", "two"),
            "ca_cert_identifier": ("rds-ca-rsa2048-g1", "rds-ca-rsa4096-g1"), "max_allocated_storage": (100, 200),
            "tags": ({"a": "1"}, {"a": "2"}),
        }),
    "aws_db_subnet_group": (
        {"subnet_ids": ["subnet-1", "subnet-2"]},
        {"name": ("one", "two"), "subnet_ids": (["subnet-1", "subnet-2"], ["subnet-1", "subnet-3"]),
         "description": ("one", "two"), "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_db_parameter_group": (
        {"family": "postgres16"},
        {"name": ("one", "two"), "family": ("postgres16", "postgres17"), "description": ("one", "two"),
         "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_security_group": (
        {},
        {"name": ("one", "two"), "description": ("one", "two"), "vpc_id": ("vpc-1", "vpc-2"),
         "tags": ({"a": "1"}, {"a": "2"}), "revoke_rules_on_delete": (True, False),
         "ingress": ([RULE], [{**RULE, "cidr_blocks": ["10.1.0.0/16"]}]),
         "egress": ([RULE], [{**RULE, "cidr_blocks": ["10.1.0.0/16"]}])}),
    "aws_vpc_security_group_ingress_rule": (
        {"security_group_id": "sg-1", "ip_protocol": "tcp", "from_port": 5432, "to_port": 5432,
         "cidr_ipv4": "10.0.0.0/16"},
        {"security_group_id": ("sg-1", "sg-2"), "cidr_ipv4": ("10.0.0.0/16", "10.1.0.0/16"),
         "from_port": (5432, 5431), "to_port": (5432, 5433), "ip_protocol": ("tcp", "udp"),
         "description": ("one", "two")}),
    "aws_s3_bucket": (
        {},
        {"bucket": ("bucket-one", "bucket-two"), "force_destroy": (True, False),
         "object_lock_enabled": (True, False), "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_kms_key": (
        {},
        {"description": ("one", "two"), "deletion_window_in_days": (7, 14), "enable_key_rotation": (True, False),
         "key_usage": ("ENCRYPT_DECRYPT", "SIGN_VERIFY"), "multi_region": (True, False),
         "customer_master_key_spec": ("SYMMETRIC_DEFAULT", "RSA_2048"), "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_kms_alias": (
        {"name": "alias/one", "target_key_id": "k1"},
        {"name": ("alias/one", "alias/two"), "target_key_id": ("k1", "k2")}),
    "aws_rds_cluster": (
        {"engine": "aurora-postgresql"},
        {"cluster_identifier": ("one", "two"), "engine_version": ("16.4", "16.6"), "storage_encrypted": (False, True),
         "kms_key_id": (K1, K2), "database_name": ("one", "two"), "master_username": ("one", "two"),
         "availability_zones": (["eu-west-1a"], ["eu-west-1b"]), "db_subnet_group_name": ("one", "two"),
         "vpc_security_group_ids": (["sg-1"], ["sg-2"]), "deletion_protection": (True, False),
         "skip_final_snapshot": (True, False), "backup_retention_period": (7, 14), "port": (5433, 5434),
         "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_efs_file_system": (
        {},
        {"creation_token": ("one", "two"), "encrypted": (False, True), "kms_key_id": (K1, K2),
         "performance_mode": ("generalPurpose", "maxIO"), "throughput_mode": ("elastic", "bursting"),
         "availability_zone_name": ("eu-west-1a", "eu-west-1b"), "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_ebs_volume": (
        {"availability_zone": "eu-west-1a", "size": 10},
        {"availability_zone": ("eu-west-1a", "eu-west-1b"), "size": (10, 20), "encrypted": (False, True),
         "kms_key_id": (K1, K2), "type": ("gp2", "gp3"), "snapshot_id": ("snap-1", "snap-2"),
         "final_snapshot": (True, False), "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_ecr_repository": (
        {"name": "one"},
        {"name": ("one", "two"), "image_tag_mutability": ("IMMUTABLE", "MUTABLE"), "force_delete": (True, False),
         "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_iam_role": (
        {"assume_role_policy": ROLE},
        {"name": ("one", "two"), "path": ("/one/", "/two/"), "description": ("one", "two"),
         "max_session_duration": (7200, 3600), "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_cloudwatch_log_group": (
        {},
        {"name": ("one", "two"), "retention_in_days": (7, 14), "kms_key_id": (K1, K2),
         "skip_destroy": (True, False), "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_secretsmanager_secret": (
        {},
        {"name": ("one", "two"), "description": ("one", "two"), "kms_key_id": ("k1", "k2"),
         "recovery_window_in_days": (7, 14), "tags": ({"a": "1"}, {"a": "2"})}),
    "aws_sqs_queue": (
        {},
        {"name": ("one", "two"), "fifo_queue": (True, False), "visibility_timeout_seconds": (60, 90),
         "message_retention_seconds": (86400, 172800), "tags": ({"a": "1"}, {"a": "2"})}),
}
# Defaults the provider had already written to a real state file, for attributes that force replacement.
IN_STATE = {
    "aws_db_parameter_group": {"description": "Managed by Terraform"},
    "aws_security_group": {"description": "Managed by Terraform"},
    "aws_kms_key": {"key_usage": "ENCRYPT_DECRYPT", "customer_master_key_spec": "SYMMETRIC_DEFAULT",
                    "bypass_policy_lockout_safety_check": False},
    "aws_iam_role": {"path": "/"},
    "aws_sqs_queue": {"fifo_queue": False},
    "aws_rds_cluster": {"engine_mode": "provisioned", "availability_zones": ["eu-west-1a"]},
}
PROVIDER = """terraform {
  required_providers {
    aws = { source = "hashicorp/aws" }
  }
}
provider "aws" {
  region                      = "eu-west-1"
  access_key                  = "none"
  secret_key                  = "none"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}
"""


def block(rtype, name, attrs):
    lines = []
    for k, v in attrs.items():
        if isinstance(v, list) and isinstance(v[0], dict):
            for item in v:
                lines += [f"  {k} {{", *(f"    {a} = {json.dumps(b)}" for a, b in item.items() if b), "  }"]
        elif v is not None:
            lines.append(f"  {k} = {json.dumps(v)}")
    return f'resource "{rtype}" "{name}" {{\n' + "\n".join(lines) + "\n}\n"


def main(tf):
    env = {**os.environ, "CHECKPOINT_DISABLE": "1", "AWS_MAX_ATTEMPTS": "1",
           "AWS_ENDPOINT_URL": "http://127.0.0.1:9"}  # a type whose plan calls AWS fails here, and is left out
    with tempfile.TemporaryDirectory() as d:

        def run(*args):
            r = subprocess.run([tf, *args], check=False, cwd=d, env=env, capture_output=True, text=True)
            if r.returncode:
                sys.exit(r.stderr)
            return r.stdout

        config, resources = PROVIDER, []
        Path(d, "main.tf").write_text(PROVIDER)
        run("init")
        schemas = next(iter(json.loads(run("providers", "schema", "-json"))["provider_schemas"].values()))
        version = json.loads(run("version", "-json"))["provider_selections"]["registry.terraform.io/hashicorp/aws"]
        for rtype, (base, attrs) in TYPES.items():
            for attr, (old, new) in attrs.items():
                # Dropping is tried from both values: one of them may be the default, which hides the effect.
                for case, held, value in (("change", old, new), ("unset", old, None), ("unset2", new, None)):
                    if (case != "change" and attr in base) or (case != "unset" and new is None):
                        continue
                    state = {"id": "i-1", "region": "eu-west-1", **IN_STATE.get(rtype, {}), **base, attr: held}
                    name = f"{attr}__{case}"
                    config += block(rtype, name, {**base, attr: value})
                    resources.append({
                        "mode": "managed", "type": rtype, "name": name,
                        "provider": 'provider["registry.terraform.io/hashicorp/aws"]',
                        "instances": [{"schema_version": schemas["resource_schemas"][rtype]["version"],
                                       "attributes": state}]})
        Path(d, "main.tf").write_text(config)
        Path(d, "terraform.tfstate").write_text(json.dumps(
            {"version": 4, "terraform_version": "1.17.3", "serial": 1, "lineage": "x", "outputs": {},
             "resources": resources}))
        run("plan", "-refresh=false", "-out=p")
        plan = json.loads(run("show", "-json", "p"))
        out = {}
        for c in plan["resource_changes"]:
            attr, case = c["name"].split("__")
            forced = [p[0] for p in c["change"].get("replace_paths", [])]
            before, after = c["change"]["before"], c["change"]["after"]
            unknown = c["change"].get("after_unknown", {})
            if attr in forced:
                effect = "replace"
            elif forced:
                sys.exit(f"{c['address']} is replaced because of {forced}, not the attribute under test")
            elif unknown.get(attr) is True or before.get(attr) != after.get(attr):
                effect = "update"
            else:
                effect = "keep"
            entry = out.setdefault(c["type"], {}).setdefault(attr, {})
            if case == "unset2":
                case = "unset"
                if effect == "keep":
                    continue
            entry[case] = effect
            if case == "unset" and effect != "keep":
                entry["default"] = after.get(attr)
    target = Path(__file__).parent.parent / "src/modulegate/catalogue.json"
    lines = [f'  {json.dumps(t)}: {{\n' + ",\n".join(f"   {json.dumps(a)}: {json.dumps(e)}" for a, e in
             sorted(v.items())) + "\n  }" for t, v in sorted(out.items())]
    target.write_text(f'{{\n "provider": "hashicorp/aws {version}",\n "types": {{\n' + ",\n".join(lines) + "\n }\n}\n")


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
