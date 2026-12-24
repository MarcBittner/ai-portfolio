"""Two sample plans in the JSON shape of `terraform show -json`."""
from __future__ import annotations

import json


def _res(kind: str, name: str, after: dict) -> dict:
    return {"address": f"{kind}.{name}", "type": kind, "change": {"actions": ["create"], "after": after}}


def _plan(partition: str, resources: list[dict]) -> dict:
    return {"variables": {"partition": {"value": partition}}, "resource_changes": resources}


def _policy(actions, resource) -> str:
    return json.dumps({"Statement": [{"Effect": "Allow", "Action": actions, "Resource": resource}]})


SAMPLES = {
    "hand_written": {"title": "Hand-written change, GovCloud", "plan": _plan("aws-us-gov", [
        _res("aws_s3_bucket", "exports", {"bucket": "incident-exports"}),
        _res("aws_lakeformation_permissions", "analysts", {"principal": "IAM_ALLOWED_PRINCIPALS", "permissions": ["ALL"]}),
        _res("aws_iam_policy", "etl", {"name": "etl", "policy": _policy(["s3:*"], "arn:aws:s3:::incident-exports/*")}),
        _res("aws_secretsmanager_secret", "feed", {"name": "hospital-feed"}),
    ])},
    "module": {"title": "Same change through the lake zone module", "plan": _plan("aws-us-gov", [
        _res("aws_s3_bucket", "exports", {"bucket": "incident-exports"}),
        _res("aws_s3_bucket_public_access_block", "exports", {"bucket": "incident-exports", "block_public_acls": True}),
        _res("aws_s3_bucket_server_side_encryption_configuration", "exports", {"bucket": "incident-exports"}),
        _res("aws_lakeformation_permissions", "analysts",
             {"principal": "arn:aws-us-gov:iam::111122223333:role/analyst", "permissions": ["SELECT"]}),
        _res("aws_iam_policy", "etl", {"name": "etl", "policy": _policy(
            ["s3:GetObject", "s3:PutObject"], "arn:aws-us-gov:s3:::incident-exports/*")}),
        _res("aws_secretsmanager_secret", "feed", {"name": "hospital-feed"}),
        _res("aws_secretsmanager_secret_rotation", "feed", {"secret_id": "hospital-feed"}),
    ])},
}
