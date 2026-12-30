import json

import pytest

from renderreach import sample
from renderreach.review import FIXES, PlanError, review


def ids(result):
    return {f["id"] for f in result["findings"]}


def test_shipped_plan_is_blocked_with_every_path():
    r = review(sample.plan())
    assert ids(r) == set(FIXES)
    assert r["verdict"] == "block"
    assert all(f["evidence"] and f["terraform"] for f in r["findings"])


@pytest.mark.parametrize("fix", sorted(FIXES))
def test_each_fix_closes_its_own_path_and_no_other(fix):
    assert ids(review(sample.plan(), [fix])) == set(FIXES) - {fix}


def test_all_fixes_pass_and_the_input_is_not_changed():
    plan = sample.plan()
    r = review(plan, list(FIXES))
    assert (r["verdict"], r["findings"]) == ("pass", [])
    assert plan == sample.plan()


def test_unknown_policy_is_never_a_pass():
    r = review(sample.plan(unknown_policy=True), list(FIXES))
    assert r["verdict"] == "incomplete"
    assert "aws_iam_role_policy.worker" in r["gaps"][0]


def test_secret_values_are_not_echoed():
    assert "made-up-not-a-real-token" not in json.dumps(review(sample.plan()))


def test_explicit_deny_closes_the_secret_read():
    plan = sample.plan()
    plan["resource_changes"].append({"address": "aws_iam_role_policy.deny", "type": "aws_iam_role_policy", "change": {"after": {
        "role": "render-worker", "policy": json.dumps({"Statement": [{"Effect": "Deny", "Action": "secretsmanager:*", "Resource": "*"}]})}}})
    assert "secret-read" not in ids(review(plan))


@pytest.mark.parametrize("bad,field", [({}, "resource_changes"), ({"resource_changes": [1]}, "resource_changes[0]"),
                                       ({"resource_changes": []}, "aws_ecs_task_definition"),
                                       ({"resource_changes": [{"address": "a.b", "type": "aws_ecs_task_definition", "change": {"after": {"container_definitions": "x"}}}]}, "a.b")])
def test_wrong_input_names_the_field(bad, field):
    with pytest.raises(PlanError) as e:
        review(bad)
    assert field in str(e.value)


@pytest.mark.parametrize("drop", ["aws_ecs_service.worker", "aws_iam_role_policy.worker", "aws_security_group.worker"])
def test_missing_part_is_never_a_pass(drop):
    plan = sample.plan()
    plan["resource_changes"] = [r for r in plan["resource_changes"] if r["address"] != drop]
    r = review(plan, list(FIXES))
    assert r["verdict"] == "incomplete" and r["gaps"]
