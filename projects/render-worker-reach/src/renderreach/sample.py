"""A made-up `terraform show -json` plan for an imaginary screenshot service."""

from __future__ import annotations

import json

ACCOUNT = "arn:aws:iam::111122223333"


def _row(address: str, after: dict, unknown: dict | None = None) -> dict:
    return {"address": address, "type": address.split(".")[0], "change": {"actions": ["create"], "after": after, "after_unknown": unknown or {}}}


def _policy(*statements: tuple) -> str:
    return json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": a, "Resource": r} for a, r in statements]})


def plan(unknown_policy: bool = False) -> dict:
    container = {"name": "browser", "image": "example/render-worker:1", "privileged": True,
                 "environment": [{"name": "SNAPSHOT_BUCKET", "value": "example-snapshots"}, {"name": "AGENT_API_TOKEN", "value": "made-up-not-a-real-token"}]}
    policy = _row("aws_iam_role_policy.worker", {"role": "render-worker", "policy": _policy(
        (["s3:*"], "*"), (["secretsmanager:GetSecretValue"], "*"), (["sqs:ReceiveMessage", "sqs:DeleteMessage"], "arn:aws:sqs:us-east-1:111122223333:render-jobs"))})
    if unknown_policy:
        policy = _row("aws_iam_role_policy.worker", {"role": "render-worker"}, {"policy": True})
    return {"format_version": "1.2", "resource_changes": [
        _row("aws_ecs_task_definition.worker", {"family": "render-worker", "task_role_arn": f"{ACCOUNT}:role/render-worker",
                                                "container_definitions": json.dumps([container]), "tags": {"untrusted_input": "true"}}),
        policy,
        _row("aws_ecs_service.worker", {"name": "render-worker", "network_configuration": [{"assign_public_ip": True, "security_groups": ["sg-worker"]}]}),
        _row("aws_security_group.worker", {"id": "sg-worker", "name": "worker", "ingress": [],
                                           "egress": [{"protocol": "-1", "from_port": 0, "to_port": 0, "cidr_blocks": ["0.0.0.0/0"]}]}),
        _row("aws_security_group.db", {"id": "sg-db", "name": "db", "egress": [],
                                       "ingress": [{"protocol": "tcp", "from_port": 5432, "to_port": 5432, "cidr_blocks": ["10.0.0.0/8"]}]}),
        _row("aws_launch_template.render_hosts", {"name": "render-hosts", "metadata_options": [{"http_tokens": "optional", "http_put_response_hop_limit": 2}]}),
    ]}
