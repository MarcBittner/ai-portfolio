"""Cases worked out by hand from the documented IAM rules, before the evaluator existed."""

import json
from time import monotonic

import pytest

from perimeter.policy import MISSING, PolicyError, Request, Unknown, decide, parse_policy

ALLOW_ALL = parse_policy(
    json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*"}]}), "Full"
)


def deny(condition, action="s3:GetObject", **extra):
    body = {"Sid": "D", "Effect": "Deny", "Action": action, "Resource": "*", "Condition": condition, **extra}
    return parse_policy(json.dumps({"Version": "2012-10-17", "Statement": [body]}), "P")


def verdict(policy, ctx, action="s3:GetObject", resource="arn:aws-us-gov:s3:::records/a.csv"):
    return decide([("ou", [ALLOW_ALL, policy])], Request(action, resource, ctx)).verdict


@pytest.mark.parametrize(
    "operator, value, logged, expected",
    [
        # A missing key: a positive test is false, a negated one is true, IfExists is always true.
        ("StringEquals", "vpc-1", MISSING, "ALLOW"),
        ("StringNotEquals", "vpc-1", MISSING, "DENY"),
        ("StringEqualsIfExists", "vpc-1", MISSING, "DENY"),
        ("StringNotEqualsIfExists", "vpc-1", MISSING, "DENY"),
        ("ForAllValues:StringEquals", "vpc-1", MISSING, "DENY"),
        ("ForAnyValue:StringNotEquals", "vpc-1", MISSING, "ALLOW"),
        ("Null", "true", MISSING, "DENY"),
        ("Null", "false", MISSING, "ALLOW"),
        # Several policy values: positive means any of them, negated means none of them.
        ("StringNotEquals", ["vpc-1", "vpc-2"], ["vpc-2"], "ALLOW"),
        ("StringNotEquals", ["vpc-1", "vpc-2"], ["vpc-3"], "DENY"),
        ("StringLike", "VPC-*", ["vpc-3"], "ALLOW"),
        ("StringEqualsIgnoreCase", "VPC-3", ["vpc-3"], "DENY"),
        # A value the log does not hold is never read as a pass.
        ("StringNotEquals", "vpc-1", Unknown("not logged"), "UNKNOWN"),
        ("Null", "true", Unknown("not logged"), "UNKNOWN"),
    ],
)
def test_operators(operator, value, logged, expected):
    assert verdict(deny({operator: {"aws:SourceVpc": value}}), {"aws:sourcevpc": logged}) == expected


def test_every_condition_must_hold_and_a_false_one_settles_an_unknown():
    p = deny({"StringNotEquals": {"aws:SourceVpc": "vpc-1"}, "Bool": {"aws:ViaAWSService": "false"}})
    unknown = Unknown("not logged")
    assert verdict(p, {"aws:sourcevpc": unknown, "aws:viaawsservice": ["true"]}) == "ALLOW"
    assert verdict(p, {"aws:sourcevpc": unknown, "aws:viaawsservice": ["false"]}) == "UNKNOWN"
    assert verdict(p, {"aws:sourcevpc": ["vpc-9"], "aws:viaawsservice": ["false"]}) == "DENY"


def test_ip_ranges():
    p = deny({"NotIpAddress": {"aws:SourceIp": ["198.51.100.0/24"]}})
    assert verdict(p, {"aws:sourceip": ["198.51.100.7"]}) == "ALLOW"
    assert verdict(p, {"aws:sourceip": ["203.0.113.7"]}) == "DENY"


def test_an_arn_written_for_another_partition_never_matches():
    ctx = {"aws:principalarn": ["arn:aws-us-gov:iam::100000000101:role/break-glass"]}
    assert verdict(deny({"ArnNotLike": {"aws:PrincipalArn": "arn:aws:iam::*:role/break-glass"}}), ctx) == "DENY"
    assert verdict(deny({"ArnNotLike": {"aws:PrincipalArn": "arn:aws-us-gov:iam::*:role/break-glass"}}), ctx) == "ALLOW"


def test_arn_wildcards_do_not_cross_a_colon():
    p = deny({"ArnLike": {"aws:PrincipalArn": "arn:aws-us-gov:iam::1*:role/x"}})
    assert verdict(p, {"aws:principalarn": ["arn:aws-us-gov:iam::100000000101:role/x"]}) == "DENY"
    p = deny({"ArnLike": {"aws:PrincipalArn": "arn:aws-us-gov:*:role/x"}})
    assert verdict(p, {"aws:principalarn": ["arn:aws-us-gov:iam::100000000101:role/x"]}) == "ALLOW"


def test_actions_ignore_case_and_notaction_inverts():
    assert verdict(deny({}, action="S3:get*"), {}) == "DENY"
    p = parse_policy('{"Statement":{"Effect":"Deny","NotAction":["s3:*"],"Resource":"*"}}', "P")
    assert verdict(p, {}) == "ALLOW"
    assert verdict(p, {}, action="kms:Decrypt") == "DENY"


def test_resources():
    p = parse_policy(
        '{"Statement":[{"Effect":"Deny","Action":"s3:*","NotResource":["arn:aws-us-gov:s3:::tools/*"]}]}', "P"
    )
    assert verdict(p, {}, resource="arn:aws-us-gov:s3:::tools/x") == "ALLOW"
    assert verdict(p, {}, resource="arn:aws-us-gov:s3:::records/x") == "DENY"
    assert verdict(p, {}, resource=None) == "UNKNOWN"


def test_every_level_must_allow_and_any_level_can_deny():
    nothing = parse_policy('{"Statement":[{"Effect":"Allow","Action":"kms:*","Resource":"*"}]}', "KmsOnly")
    req = Request("s3:GetObject", "x", {})
    assert decide([("root", [ALLOW_ALL]), ("ou", [ALLOW_ALL])], req).verdict == "ALLOW"
    missing_allow = decide([("root", [ALLOW_ALL]), ("ou", [nothing])], req)
    assert (missing_allow.verdict, missing_allow.node, missing_allow.sid) == ("DENY", "ou", None)
    denied = decide([("root", [ALLOW_ALL, deny({})]), ("ou", [ALLOW_ALL])], req)
    assert (denied.verdict, denied.node, denied.sid) == ("DENY", "root", "D")


@pytest.mark.parametrize(
    "text, message",
    [
        ("{", "line 1"),
        ("[]", "Statement"),
        ('{"Statement":[]}', "Statement"),
        ('{"Statement":[{"Effect":"deny","Action":"*","Resource":"*"}]}', "Effect"),
        ('{"Statement":[{"Effect":"Deny","Principal":"*","Action":"*","Resource":"*"}]}', "Principal"),
        ('{"Statement":[{"Effect":"Deny","Action":"*"}]}', "Resource"),
        ('{"Statement":[{"Effect":"Deny","Action":"*","NotAction":"x:y","Resource":"*"}]}', "NotAction"),
        ('{"Statement":[{"Effect":"Deny","Action":"*","Resource":"*","Condition":{"StringNotEqual":{"a":"b"}}}]}',
         "StringNotEqual"),
        ('{"Statement":{"Effect":"Deny","Action":"*","Resource":"*","Condition":{"IpAddress":{"a":"10.0.0.0/99"}}}}',
         "10.0.0.0/99"),
        ('{"Statement":[{"Effect":"Deny","Action":[1],"Resource":"*"}]}', "text"),
    ],
)
def test_bad_policies_are_refused_with_the_place(text, message):
    with pytest.raises(PolicyError, match=message):
        parse_policy(text, "P")


def test_a_pattern_with_many_stars_is_answered_at_once():
    p = parse_policy(json.dumps({"Statement": {"Effect": "Deny", "Action": "*", "Resource": "*a" * 25 + "*b"}}), "P")
    start = monotonic()
    assert verdict(p, {}, resource="a" * 300) == "ALLOW"
    assert verdict(p, {}, resource="a" * 300 + "b") == "DENY"
    assert monotonic() - start < 1


@pytest.mark.parametrize(
    "pattern, value, hit",
    [
        ("a*c", "abc", True),
        ("a*c", "abcd", False),
        ("*ab", "aab", True),
        ("a*b?c*", "axbxbyc", True),
        ("a*a", "a", False),
        ("a.c", "abc", False),
        ("**", "", True),
    ],
)
def test_wildcards(pattern, value, hit):
    p = parse_policy(json.dumps({"Statement": {"Effect": "Deny", "Action": "*", "Resource": pattern}}), "P")
    assert verdict(p, {}, resource=value) == ("DENY" if hit else "ALLOW")


@pytest.mark.parametrize("text", ['{"Statement": "\\ud800"}', "[" + "9" * 5000 + "]"])
def test_text_python_cannot_hold_is_refused_in_plain_words(text):
    with pytest.raises(PolicyError, match="^The policy (holds|is)"):
        parse_policy(text, "P")
