"""Writes the sample workspaces: a file that calls the module, and the state Terraform would hold for it."""

import hashlib
import json
from pathlib import Path

OUT = Path(__file__).parent.parent / "src/modulegate/sample/workspaces"
# name, team, version rule, region, zones with a replica, inputs that differ from the defaults
WORKSPACES = [
    ("payments-prod", "Payments", "~> 3.0", "eu-west-1", [], {
        "instance_class": "db.m7g.large", "allocated_storage": 400, "storage_encrypted": True,
        "deletion_protection": True}),
    ("identity-prod", "Identity", "~> 3.2", "eu-west-1", ["eu-west-1a", "eu-west-1b"], {
        "instance_class": "db.m7g.large", "allocated_storage": 200, "storage_encrypted": True}),
    ("ledger-prod", "Finance systems", "~> 3.1", "eu-west-1", [], {
        "instance_class": "db.m7g.xlarge", "allocated_storage": 900}),
    ("ci-runners", "Build platform", ">= 3.0", "us-east-1", [], {
        "storage_encrypted": True, "skip_final_snapshot": True}),
    ("telemetry-prod", "Observability", "~> 3.2", "us-east-1", ["us-east-1c"], {
        "instance_class": "db.m7g.large", "allocated_storage": 600, "storage_encrypted": True}),
    ("vault-prod", "Security", "~> 3.0", "us-east-1", [], {
        "storage_encrypted": True, "deletion_protection": True}),
    ("analytics-staging", "Data", "3.2.0", "eu-west-1", [], {
        "storage_encrypted": True, "skip_final_snapshot": True}),
    ("partner-portal-dev", "Partner portal", "~> 3.2.0", "eu-west-1", [], {
        "allocated_storage": 20, "storage_encrypted": True, "skip_final_snapshot": True}),
]


def ident(prefix, *seed, size=16):
    return prefix + hashlib.sha256("/".join(seed).encode()).hexdigest()[:size]


def call(name, rule, inputs):
    def rows(pairs):
        width = max(len(k) for k in pairs)
        return "\n".join(f"  {k:<{width}} = {json.dumps(v)}" for k, v in pairs.items())

    source = {"source": "registry.internal.example/platform/postgres/aws", "version": rule}
    body = rows(source) + "\n\n" + rows(inputs)
    return (f'module "db" {{\n{body}\n}}\n\noutput "database_endpoint" {{\n'
            "  value = module.db.endpoint\n}\n")


def state(name, region, zones, given):
    account = "111122223333"
    sg, vpc = ident("sg-0", name, "sg"), ident("vpc-0", name)
    inputs = {"instance_class": "db.t4g.medium", "allocated_storage": 50, "storage_encrypted": False,
              "deletion_protection": False, "skip_final_snapshot": False, **given}

    def database(identifier, **more):
        domain = f"{identifier}.{ident('c', name, region, size=11)}.{region}.rds.amazonaws.com"
        return {
            "id": ident("db-", identifier, size=26).upper().replace("DB-", "db-"), "identifier": identifier,
            "arn": f"arn:aws:rds:{region}:{account}:db:{identifier}", "address": domain, "endpoint": f"{domain}:5432",
            "allocated_storage": inputs["allocated_storage"], "apply_immediately": False,
            "auto_minor_version_upgrade": True, "copy_tags_to_snapshot": False, "db_subnet_group_name": name,
            "dedicated_log_volume": False, "delete_automated_backups": True, "deletion_protection": False,
            "engine": "postgres", "engine_version": "16", "engine_version_actual": "16.4",
            "instance_class": inputs["instance_class"], "max_allocated_storage": 0, "monitoring_interval": 0,
            "multi_az": False, "performance_insights_enabled": False, "port": 5432, "publicly_accessible": False,
            "region": region, "skip_final_snapshot": True, "storage_encrypted": inputs["storage_encrypted"],
            "storage_type": "gp3", "username": "app", "listener_endpoint": [],
            "replicas": [], "master_user_secret": [], "tags_all": {}, "vpc_security_group_ids": [sg], **more}

    def resource(rtype, rname, *instances):
        return {"module": "module.db", "mode": "managed", "type": rtype, "name": rname,
                "provider": 'provider["registry.terraform.io/hashicorp/aws"]',
                "instances": [{**({"index_key": k} if k is not None else {}), "schema_version": version,
                               "attributes": a, "sensitive_attributes": [
                                   [{"type": "get_attr", "value": v}] for v in ("password", "password_wo")
                                   if rtype == "aws_db_instance"]} for k, version, a in instances]}

    resources = [
        resource("aws_db_instance", "this", (None, 2, database(
            name, availability_zone=region + "a", backup_retention_period=7, replicate_source_db="",
            deletion_protection=inputs["deletion_protection"], skip_final_snapshot=inputs["skip_final_snapshot"],
            final_snapshot_identifier=f"{name}-final", manage_master_user_password=True, replicas=[f"{name}-{z}" for z in zones],
            master_user_secret=[{"kms_key_id": f"arn:aws:kms:{region}:{account}:key/{ident('', name, 'key', size=32)}",
                                 "secret_arn": f"arn:aws:secretsmanager:{region}:{account}:secret:rds!db-{name}",
                                 "secret_status": "active"}]))),
        resource("aws_db_subnet_group", "this", (None, 0, {
            "id": name, "name": name, "arn": f"arn:aws:rds:{region}:{account}:subgrp:{name}", "region": region,
            "description": f"Subnets for {name}", "subnet_ids": given["subnet_ids"], "vpc_id": vpc,
            "supported_network_types": ["IPV4"], "tags_all": {}})),
        resource("aws_security_group", "this", (None, 1, {
            "id": sg, "name": f"{name}-db", "description": "Postgres clients", "vpc_id": vpc, "region": region,
            "arn": f"arn:aws:ec2:{region}:{account}:security-group/{sg}", "revoke_rules_on_delete": False,
            "ingress": [], "egress": [], "tags_all": {}})),
        resource("aws_vpc_security_group_ingress_rule", "clients", ("10.0.0.0/8", 0, {
            "id": ident("sgr-0", name), "security_group_id": sg, "cidr_ipv4": "10.0.0.0/8", "ip_protocol": "tcp",
            "from_port": 5432, "to_port": 5432, "region": region, "tags_all": {},
            "arn": f"arn:aws:ec2:{region}:{account}:security-group-rule/{ident('sgr-0', name)}",
            "security_group_rule_id": ident("sgr-0", name)})),
    ]
    if zones:
        resources.insert(0, resource("aws_db_instance", "replica", *(
            (i, 2, database(f"{name}-{z}", availability_zone=z, backup_retention_period=0, replicate_source_db=name))
            for i, z in enumerate(zones))))
    return {"version": 4, "terraform_version": "1.17.3", "serial": 41, "outputs": {},
            "lineage": ident("", name, "lineage", size=32), "resources": resources}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    index = []
    for name, team, rule, region, zones, own in WORKSPACES:
        inputs = {"name": name, "vpc_id": ident("vpc-0", name),
                  "subnet_ids": [ident("subnet-0", name, "a"), ident("subnet-0", name, "b")], **own}
        if zones:
            inputs["replica_zones"] = zones
        (OUT / f"{name}.tf").write_text(call(name, rule, inputs))
        (OUT / f"{name}.tfstate.json").write_text(json.dumps(state(name, region, zones, inputs), indent=2) + "\n")
        index.append({"name": name, "team": team})
    (OUT / "index.json").write_text(json.dumps(index, indent=2) + "\n")
