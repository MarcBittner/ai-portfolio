import json

import pytest

from cloudmove.checks import secret_values, secrets_in_manifest, wildcards
from cloudmove.parts import DEFAULTS


def test_the_exact_grant_has_no_wildcard(catalog):
    view = catalog.compare(DEFAULTS)
    assert view["rights"]["aws"] and view["rights"]["gcp"]
    assert view["refusals"] == []


def test_a_wildcard_grant_is_refused_on_both_clouds(catalog):
    view = catalog.compare({**DEFAULTS, "grant": "wildcard"})
    assert [r["part"] for r in view["refusals"]] == ["access"]
    assert {r["cloud"] for r in view["rights"]["refused"]} == {"aws", "gcp"}


@pytest.mark.parametrize(
    "action,resource,refused",
    [
        ("s3:*", "arn:aws:s3:::one-bucket/*", True),
        ("s3:GetObject", "*", True),
        ("s3:GetObject", "arn:aws:s3:::*", True),
        ("sqs:SendMessage", "arn:aws:sqs:us-west-2:111122223333:*", True),
        ("s3:GetObject", "arn:aws:s3:::one-bucket/*", False),
    ],
)
def test_wildcard_rule(action, resource, refused):
    policy = json.dumps({"Statement": [{"Effect": "Allow", "Action": [action], "Resource": [resource]}]})
    found = wildcards("aws", [{"type": "aws_iam_role_policy", "name": "access_app", "values": {"policy": policy}}])
    assert bool(found) is refused


@pytest.mark.parametrize("role", ["roles/owner", "roles/editor", "roles/viewer"])
def test_google_basic_roles_are_refused(role):
    resource = {"type": "google_project_iam_member", "name": "access_broad", "values": {"role": role, "project": "p"}}
    assert wildcards("gcp", [resource])


def test_no_secret_value_in_any_plan_or_manifest(catalog):
    for plans in catalog.plans.values():
        for plan in plans.values():
            assert secret_values(plan["resources"]) == []
    for path in (catalog.root / "gitops").rglob("*.yaml"):
        assert secrets_in_manifest(path.read_text()) == [], path


def test_a_planted_secret_is_seen():
    assert secret_values([{"address": "a.b", "values": {"password": "hunter2"}}]) == ["a.b: password"]
    assert secrets_in_manifest("kind: Secret\nstringData: {token: abc}\n")
    env = "kind: Deployment\nspec: {template: {spec: {containers: [{env: [{name: DB_PASSWORD, value: x}]}]}}}\n"
    assert secrets_in_manifest(env)
