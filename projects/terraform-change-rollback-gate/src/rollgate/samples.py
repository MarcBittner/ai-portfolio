"""Fictional plans for a roadside dispatch service."""

from __future__ import annotations


def rc(address: str, actions: list[str], before: dict | None = None, after: dict | None = None) -> dict:
    return {"address": address, "type": address.split(".")[-2], "change": {"actions": actions, "before": before, "after": after}}


def plan(*changes: dict) -> dict:
    return {"format_version": "1.2", "resource_changes": list(changes)}


SAMPLES = {
    "dispatch-release": {
        "title": "Release a new version of the dispatch API",
        "plan": plan(
            rc("aws_ecs_task_definition.dispatch_api", ["delete", "create"], {"image": "dispatch:41"}, {"image": "dispatch:42"}),
            rc("aws_ecs_service.dispatch_api", ["update"], {"desired_count": 6}, {"desired_count": 6}),
            rc("aws_lambda_function.eta_estimator", ["update"], {"memory_size": 512}, {"memory_size": 1024}),
        ),
    },
    "jobs-db-rename": {
        "title": "Tidy-up: rename the jobs database",
        "plan": plan(
            rc("aws_db_instance.jobs", ["delete", "create"], {"identifier": "jobs", "deletion_protection": True}, {"identifier": "dispatch-jobs"}),
            rc("aws_lambda_function.job_writer", ["update"], {}, {}),
        ),
    },
    "open-ssh": {
        "title": "Quick debugging access for a provider integration",
        "plan": plan(
            rc("aws_security_group.provider_gateway", ["update"], {"ingress": []}, {"ingress": [{"from_port": 22, "cidr_blocks": ["0.0.0.0/0"]}]}),
        ),
    },
    "db-resize": {
        "title": "Bigger database before the winter storm season",
        "plan": plan(
            rc("aws_db_instance.jobs", ["update"], {"instance_class": "db.r6g.large", "deletion_protection": True}, {"instance_class": "db.r6g.2xlarge", "deletion_protection": True}),
            rc("datadog_monitor.db_latency", ["update"], {}, {}),
        ),
    },
    "add-dashboard": {
        "title": "Add a log group and an alarm",
        "plan": plan(
            rc("aws_cloudwatch_log_group.towing_events", ["create"], None, {"retention_in_days": 30}),
            rc("datadog_monitor.towing_queue_depth", ["create"], None, {}),
        ),
    },
}
