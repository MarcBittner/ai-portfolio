"""Plans the demo can show: a clean service module and three that the checks stop."""

from __future__ import annotations

import copy

TAGS = {"owner": "platform", "service": "orders-api", "env": "prod"}


def _rc(address: str, type_: str, after: dict, actions: list[str] | None = None) -> dict:
    return {"address": address, "type": type_, "change": {"actions": actions or ["create"], "after": after}}


def _service(db_after: dict, extra: list[dict] | None = None) -> dict:
    return {"resource_changes": [
        _rc("module.orders_api.aws_db_instance.main", "aws_db_instance", db_after),
        _rc("module.orders_api.aws_cloudwatch_log_group.app", "aws_cloudwatch_log_group", {"retention_in_days": 400}),
        _rc("module.orders_api.aws_sqs_queue.events", "aws_sqs_queue", {"tags": TAGS}),
        *(extra or []),
    ]}


GOOD_DB = {"storage_encrypted": True, "publicly_accessible": False, "backup_retention_period": 14, "tags": TAGS}

SAMPLES = {
    "new_service": {"title": "New service from the paved-road module", "plan": _service(GOOD_DB)},
    "shortcut_db": {"title": "Quick database for a demo (unencrypted, public, no backups)", "plan": _service({"storage_encrypted": False, "publicly_accessible": True, "backup_retention_period": 0, "tags": {"owner": "platform"}})},
    "debug_ssh": {"title": "Open SSH to the world to debug", "plan": _service(GOOD_DB, [_rc("module.orders_api.aws_security_group_rule.debug", "aws_security_group_rule", {"type": "ingress", "from_port": 22, "to_port": 22, "cidr_blocks": ["0.0.0.0/0"]})])},
    "cut_logs": {"title": "Cut the log bill", "plan": {"resource_changes": [_rc("module.orders_api.aws_cloudwatch_log_group.app", "aws_cloudwatch_log_group", {"retention_in_days": 14}, ["update"])]}},
}


def plan_for(key: str) -> dict:
    return copy.deepcopy(SAMPLES[key]["plan"])
