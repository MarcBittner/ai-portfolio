"""The expected outcomes are what the AWS documentation states about each example policy.
https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.IAMPolicy.html"""
import json

import pytest

from reach import iam

BASE = "arn:aws:rds-db:us-east-2:123456789012:dbuser:"


def policy(resource, **extra):
    return iam.parse(json.dumps({"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Action": ["rds-db:connect"], "Resource": resource, **extra}]}))


def ask(p, instance, user, context=None):
    return iam.evaluate([p], "rds-db:connect", f"{BASE}{instance}/{user}", context)


def test_one_account_in_one_instance():
    p = policy([BASE + "db-ABCDEFGHIJKL01234/db_user"])
    assert ask(p, "db-ABCDEFGHIJKL01234", "db_user") == "allow"
    assert ask(p, "db-ABCDEFGHIJKL01234", "other") == "implicit deny"
    assert ask(p, "db-ZZZ", "db_user") == "implicit deny"


def test_two_accounts():
    p = policy([BASE + "db-ABCDEFGHIJKL01234/jane_doe", BASE + "db-ABCDEFGHIJKL01234/mary_roe"])
    assert ask(p, "db-ABCDEFGHIJKL01234", "mary_roe") == "allow"
    assert ask(p, "db-ABCDEFGHIJKL01234", "db_user") == "implicit deny"


def test_star_matches_all_instances_and_accounts():
    assert ask(policy([BASE + "*/*"]), "db-ANY", "anyone") == "allow"


def test_all_instances_but_only_one_account():
    p = policy([BASE + "*/jane_doe"])
    assert ask(p, "db-ANY", "jane_doe") == "allow"
    assert ask(p, "db-ANY", "mary_roe") == "implicit deny"


def test_explicit_deny_overrides_allow():
    deny = iam.parse(json.dumps({"Statement": {"Effect": "Deny", "Action": "rds-db:*", "Resource": "*"}}))
    assert iam.evaluate([policy("*"), deny], "rds-db:connect", BASE + "db-A/u") == "explicit deny"


def test_date_condition_and_a_missing_key():
    p = policy("*", Condition={"DateLessThan": {"aws:CurrentTime": "2027-03-01T00:00:00Z"}})
    assert ask(p, "a", "b", {"aws:CurrentTime": "2027-02-28T23:59:59Z"}) == "allow"
    assert ask(p, "a", "b", {"aws:CurrentTime": "2027-03-01T00:00:00Z"}) == "implicit deny"
    assert ask(p, "a", "b") == "implicit deny"


@pytest.mark.parametrize("text", ["", "[]", "{}", "[" * 3000, "x" * 4001, '{"Statement":[]}',
                                  '{"Statement":{"Effect":"Allow","Action":"*","Resource":"*","Condition":{"IpAddress":{"aws:SourceIp":"1.2.3.4"}}}}',
                                  '{"Statement":{"Effect":"Allow","Action":"*","Resource":"arn:${aws:username}"}}',
                                  '{"Statement":{"Effect":"Allow","Action":"*","Resource":"*","Principal":"*"}}'])
def test_what_it_cannot_read_gets_no_answer(text):
    with pytest.raises(iam.PolicyError):
        iam.parse(text)
