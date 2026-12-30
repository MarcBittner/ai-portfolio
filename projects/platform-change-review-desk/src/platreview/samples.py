"""Three made-up Terraform plans for a made-up team."""

from __future__ import annotations

import json


def _r(address: str, actions: list[str], before: dict | None, after: dict | None) -> dict:
    return {"address": address, "type": address.split(".")[0], "change": {"actions": actions, "before": before, "after": after}}


def _policy(actions: list[str], resources: list[str]) -> str:
    return json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": actions, "Resource": resources}]})


def _assistant() -> list[dict]:
    return [
        _r("aws_ecs_task_definition.assistant", ["create"], None, {"cpu": "1024", "memory": "4096"}),
        _r("aws_ecs_service.assistant", ["create"], None, {"name": "assistant", "desired_count": 1, "task_definition": "aws_ecs_task_definition.assistant"}),
        _r("aws_security_group.assistant", ["create"], None, {"ingress": [{"from_port": 8000, "to_port": 8000, "cidr_blocks": ["0.0.0.0/0"]}]}),
        _r("aws_iam_role_policy.assistant", ["create"], None, {"policy": _policy(["s3:*"], ["*"])}),
        _r("aws_cloudwatch_log_group.assistant", ["create"], None, {"retention_in_days": 0}),
    ]


def _cheaper() -> list[dict]:
    db = {"identifier": "orders", "instance_class": "db.r6g.xlarge", "multi_az": True, "deletion_protection": True, "storage_encrypted": True}
    table = {"name": "sessions", "hash_key": "id"}
    return [
        _r("aws_db_instance.orders", ["update"], db, {**db, "instance_class": "db.r6g.large", "multi_az": False, "deletion_protection": False}),
        _r("aws_dynamodb_table.sessions", ["delete", "create"], table, {**table, "hash_key": "session_id"}),
    ]


def _routine() -> list[dict]:
    service = {"name": "search-api", "desired_count": 3, "task_definition": "aws_ecs_task_definition.search"}
    task = {"cpu": "512", "memory": "1024"}
    return [
        _r("aws_ecs_task_definition.search", ["no-op"], task, task),
        _r("aws_ecs_service.search", ["update"], service, {**service, "desired_count": 4}),
        _r("aws_cloudwatch_log_group.search", ["create"], None, {"retention_in_days": 30}),
    ]


SAMPLES = {
    "assistant": ("Ship a new AI assistant service", "A product team wants a new service live this week.", _assistant),
    "cheaper": ("Cut the database bill", "Someone trims the database and renames a key.", _cheaper),
    "routine": ("A routine scale-up", "One more copy of a service before a busy week.", _routine),
}


def plan_for(key: str) -> dict:
    return {"format_version": "1.2", "resource_changes": SAMPLES[key][2]()}
