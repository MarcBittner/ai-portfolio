import pytest

from lockout import iam

SECRET = "arn:aws:secretsmanager:eu-west-1:1:secret:prod/a-AbCdEf"


def st(effect, action, resource="*", **more):
    return {"Effect": effect, "Action": action, "Resource": resource, **more}


@pytest.mark.parametrize("statements,allowed", [
    ([st("Allow", "secretsmanager:Get*")], True),
    ([st("Allow", "SecretsManager:getsecretvalue")], True),
    ([st("Allow", "*"), st("Deny", "secretsmanager:*")], False),
    ([st("Allow", "*", "arn:aws:secretsmanager:*:*:secret:test/*")], False),
    ([{"Effect": "Allow", "NotAction": "iam:*", "Resource": "*"}], True),
    ([{"Effect": "Allow", "Action": "*", "NotResource": "arn:aws:secretsmanager:*"}], False),
    # A conditional deny may not apply, so it does not count as protection.
    ([st("Allow", "*"), st("Deny", "*", Condition={"Bool": {"aws:MultiFactorAuthPresent": "false"}})], True),
    ([], False)])
def test_policy_decision(statements, allowed):
    assert iam.allows(statements, "secretsmanager:GetSecretValue", SECRET) is allowed


@pytest.mark.parametrize("pattern,ok", [
    ("repo:o/shop:*", True), ("repo:o/shop:ref:refs/heads/*", True), ("repo:o/shop:environment:production", False),
    ("repo:o/other:*", False), ("repo:o/*", True)])
def test_repository_trust(pattern, ok):
    trust = {"Statement": [{"Effect": "Allow", "Principal": {"Federated": "arn:aws:iam::1:oidc-provider/token.actions."
             "githubusercontent.com"}, "Action": "sts:AssumeRoleWithWebIdentity",
             "Condition": {"StringLike": {"token.actions.githubusercontent.com:sub": pattern}}}]}
    assert iam.trusts_repository(trust, "o/shop") is ok
