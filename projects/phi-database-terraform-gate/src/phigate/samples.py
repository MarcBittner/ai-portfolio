"""Fictional plans for a health benefits platform: a Rails app on Postgres."""

from __future__ import annotations

PHI = {"data_class": "phi"}


def rc(address: str, actions: list[str], after: dict | None, before: dict | None = None) -> dict:
    return {"address": address, "type": address.split(".")[0], "change": {"actions": actions, "before": before, "after": after}}


def db(**over) -> dict:
    base = {"engine": "postgres", "instance_class": "db.r6g.large", "publicly_accessible": False, "storage_encrypted": True,
            "backup_retention_period": 14, "deletion_protection": True, "tags": PHI}
    return {**base, **over}


def sg_rule(**over) -> dict:
    base = {"type": "ingress", "protocol": "tcp", "from_port": 5432, "to_port": 5432}
    return {**base, **over}


def tls(value: str) -> dict:
    return {"family": "postgres16", "parameter": [{"name": "rds.force_ssl", "value": value}]}


APP_ONLY = {"source_security_group_id": "aws_security_group.rails_app.id"}

SAMPLES = {
    "public": {
        "title": "Open the members database so an analyst can connect from home",
        "plan": {"resource_changes": [
            rc("aws_db_instance.members", ["update"], db(publicly_accessible=True), db()),
            rc("aws_security_group_rule.analyst_access", ["create"], sg_rule(cidr_blocks=["0.0.0.0/0"])),
        ]},
    },
    "replica": {
        "title": "Add a read replica for employer reports",
        "plan": {"resource_changes": [
            rc("aws_db_instance.reports_replica", ["create"],
               db(replicate_source_db="aws_db_instance.members", publicly_accessible=True, storage_encrypted=False)),
            rc("aws_db_parameter_group.reports", ["create"], tls("0")),
        ]},
    },
    "newdb": {
        "title": "New claims database, copied from a quick-start example",
        "plan": {"resource_changes": [
            rc("aws_db_instance.claims", ["create"], db(storage_encrypted=False, backup_retention_period=1, deletion_protection=False)),
        ]},
    },
    "rename": {
        "title": "Tidy-up: rename the payments database",
        "plan": {"resource_changes": [
            rc("aws_db_instance.payments", ["delete", "create"], db(identifier="payments-v2"), db(identifier="payments")),
        ]},
    },
    "safe": {
        "title": "Bigger members database before open enrollment",
        "plan": {"resource_changes": [
            rc("aws_db_instance.members", ["update"], db(instance_class="db.r6g.2xlarge"), db()),
            rc("aws_security_group_rule.app_access", ["create"], sg_rule(**APP_ONLY)),
        ]},
    },
}
