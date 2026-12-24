"""CI gate over `terraform show -json` output: python -m lakeops.gate plan.json"""
from __future__ import annotations

import json
import sys


def _doc(value) -> dict:
    try:
        return json.loads(value) if isinstance(value, str) else (value or {})
    except ValueError:
        return {}


def check(plan: dict) -> list[dict]:
    changes = [c for c in plan.get("resource_changes", []) if c["change"].get("after") is not None]
    partition = plan.get("variables", {}).get("partition", {}).get("value", "aws")
    by_type: dict[str, list] = {}
    for c in changes:
        by_type.setdefault(c["type"], []).append((c["address"], c["change"]["after"]))
    found = []

    def add(rule, address, message):
        found.append({"rule": rule, "address": address, "message": message})

    buckets = by_type.get("aws_s3_bucket", [])
    for kind, rule, message in (
        ("aws_s3_bucket_public_access_block", "s3-public-block", "bucket has no public access block"),
        ("aws_s3_bucket_server_side_encryption_configuration", "s3-encryption", "bucket has no encryption setting"),
    ):
        covered = {a.get("bucket") for _, a in by_type.get(kind, [])}
        for address, after in buckets:
            if after.get("bucket") not in covered:
                add(rule, address, message)
    for address, after in by_type.get("aws_lakeformation_permissions", []):
        if "ALL" in after.get("permissions", []) or after.get("principal") == "IAM_ALLOWED_PRINCIPALS":
            add("lake-grant-too-wide", address, "grants ALL, or grants to every IAM principal")
    for address, after in by_type.get("aws_iam_policy", []):
        statements = _doc(after.get("policy")).get("Statement", [])
        for st in statements if isinstance(statements, list) else [statements]:
            actions = st.get("Action", [])
            actions = [actions] if isinstance(actions, str) else actions
            if st.get("Effect") == "Allow" and any(a == "*" or a.endswith(":*") for a in actions):
                add("iam-wildcard", address, "allows a wildcard action")
                break
    rotated = {a.get("secret_id") for _, a in by_type.get("aws_secretsmanager_secret_rotation", [])}
    for address, after in by_type.get("aws_secretsmanager_secret", []):
        if after.get("name") not in rotated:
            add("secret-rotation", address, "secret is never rotated")
    if partition == "aws-us-gov":
        for c in changes:
            if "arn:aws:" in json.dumps(c["change"]["after"]).replace('\\"', '"'):
                add("govcloud-partition", c["address"], "hardcodes arn:aws: in a GovCloud plan")
    return found


def main(argv: list[str]) -> int:
    with open(argv[0]) as fh:
        found = check(json.load(fh))
    for f in found:
        print(f"{f['rule']}: {f['address']}: {f['message']}")
    print(f"{len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
