"""Invented releases for an employer health benefit platform."""

import json
from datetime import date, timedelta


def _res(rtype: str, name: str, **after) -> dict:
    return {"address": f"{rtype}.{name}", "type": rtype, "change": {"after": after}}


def _policy(actions, resource) -> str:
    return json.dumps(
        {
            "Version": "2012-10-17",
            "Statement": [{"Effect": "Allow", "Action": actions, "Resource": resource}],
        }
    )


def _task(env: list, secrets: list) -> str:
    return json.dumps([{"name": "app", "environment": env, "secrets": secrets}])


def _claims(fixed: bool) -> dict:
    arn = "arn:aws:s3:::claims-documents/*"
    secret = {"name": "DB_PASSWORD", "valueFrom": "arn:aws:secretsmanager:claims/db"}
    return {
        "resource_changes": [
            _res(
                "aws_db_instance",
                "claims",
                storage_encrypted=fixed,
                publicly_accessible=False,
                backup_retention_period=35 if fixed else 1,
            ),
            _res(
                "aws_iam_role_policy",
                "claims_api",
                policy=_policy(["s3:GetObject", "s3:PutObject"], arn)
                if fixed
                else _policy("s3:*", "*"),
            ),
            _res(
                "aws_ecs_task_definition",
                "claims_api",
                container_definitions=_task([], [secret])
                if fixed
                else _task([{"name": "DB_PASSWORD", "value": "example-only"}], []),
            ),
            _res("aws_cloudwatch_log_group", "claims_api", retention_in_days=400),
        ]
    }


def _portal(fixed: bool) -> dict:
    flags = {
        "block_public_acls": True,
        "block_public_policy": fixed,
        "ignore_public_acls": True,
        "restrict_public_buckets": fixed,
    }
    return {
        "resource_changes": [
            _res("aws_s3_bucket_public_access_block", "census_uploads", **flags),
            _res(
                "aws_vpc_security_group_ingress_rule",
                "portal_admin",
                from_port=443 if fixed else 22,
                cidr_ipv4="0.0.0.0/0",
            ),
            _res("aws_cloudwatch_log_group", "portal", retention_in_days=400 if fixed else 30),
        ]
    }


def _enrollment() -> dict:
    return {
        "resource_changes": [
            _res(
                "aws_db_instance",
                "enrollment",
                storage_encrypted=True,
                publicly_accessible=False,
                backup_retention_period=14,
            ),
            _res("aws_cloudwatch_log_group", "enrollment", retention_in_days=400),
        ]
    }


PLANS = {
    "claims-api": (_claims(False), _claims(True)),
    "employer-portal": (_portal(False), _portal(True)),
    "enrollment-worker": (_enrollment(), _enrollment()),
}

RELEASES = [
    ("claims-api", "Store claim attachments", "Dana R.", "4f2a91c"),
    ("employer-portal", "Upload employee census files", "Luis M.", "b07e3d5"),
    ("enrollment-worker", "Nightly enrollment sync", "Priya S.", "9c1d44a"),
]

VULNS = [
    ("CVE-SAMPLE-1042", "claims-api", "pyjwt", "critical", 3, "2.10.1"),
    ("CVE-SAMPLE-0877", "claims-api", "urllib3", "medium", 20, "2.5.0"),
    ("CVE-SAMPLE-0651", "employer-portal", "lodash", "high", 41, "4.17.21"),
    ("CVE-SAMPLE-0990", "enrollment-worker", "openssl", "high", 12, "3.0.17"),
]


def state(today: date) -> dict:
    return {
        "releases": {
            s: {
                "service": s,
                "title": title,
                "author": author,
                "commit": sha,
                "plan": PLANS[s][0],
                "gate": None,
                "released_by": None,
            }
            for s, title, author, sha in RELEASES
        },
        "vulns": [
            {
                "id": vid,
                "service": service,
                "package": package,
                "severity": severity,
                "first_seen": (today - timedelta(days=age)).isoformat(),
                "fixed_in": fixed_in,
                "status": "open",
                "accepted_until": None,
                "reason": None,
            }
            for vid, service, package, severity, age, fixed_in in VULNS
        ],
        "evidence": [],
    }
