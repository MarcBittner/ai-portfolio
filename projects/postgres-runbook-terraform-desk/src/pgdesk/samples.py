"""Synthetic Terraform plans (the shape of `terraform show -json`) for a fictional payments database fleet."""

DB = {"multi_az": True, "backup_retention_period": 14, "deletion_protection": True, "publicly_accessible": False, "engine_version": "16.3", "allocated_storage": 1000, "instance_class": "db.r6g.xlarge", "identifier": "ledger-primary"}


def _rc(addr: str, actions: list[str], before: dict, after: dict) -> dict:
    return {"address": addr, "type": "aws_db_instance", "change": {"actions": actions, "before": before, "after": after}}


SAMPLES = {
    "window-resize": {
        "title": "Bigger class for the ledger database, in the maintenance window",
        "plan": {"resource_changes": [_rc("aws_db_instance.ledger_primary", ["update"], DB, {**DB, "instance_class": "db.r6g.2xlarge"})]},
    },
    "immediate-resize": {
        "title": "Same resize, but apply_immediately is on",
        "plan": {"resource_changes": [_rc("aws_db_instance.ledger_primary", ["update"], DB, {**DB, "instance_class": "db.r6g.2xlarge", "apply_immediately": True})]},
    },
    "shrink-storage": {
        "title": "Tidy-up: lower allocated storage on the events database",
        "plan": {"resource_changes": [_rc("aws_db_instance.events_store", ["delete", "create"], {**DB, "identifier": "events-store", "allocated_storage": 4000}, {**DB, "identifier": "events-store", "allocated_storage": 2500})]},
    },
    "major-upgrade": {
        "title": "Postgres 15 to 16 on the reporting database",
        "plan": {"resource_changes": [_rc("aws_db_instance.reporting", ["update"], {**DB, "engine_version": "15.5"}, {**DB, "engine_version": "16.3"})]},
    },
    "backups-off": {
        "title": "Cost cut: backups off and Multi-AZ off on payments",
        "plan": {"resource_changes": [_rc("aws_db_instance.payments_api", ["update"], DB, {**DB, "backup_retention_period": 0, "multi_az": False})]},
    },
}
