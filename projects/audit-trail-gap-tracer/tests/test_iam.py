"""Policy evaluation cases worked out by hand from the AWS evaluation rules."""

import time

from auditpath.iam import Actor, Target, decide, like, statements

ADMIN = Actor("arn:aws:iam::111111111111:role/platform-admin", "workload")
BREAK_GLASS = Actor("arn:aws:iam::111111111111:role/break-glass-audit", "workload")
ROOT = Actor("arn:aws:iam::111111111111:root", "workload", is_root=True)


def pol(*stmts):
    return statements({"Version": "2012-10-17", "Statement": list(stmts)}, "test")


ALLOW_ALL = pol({"Effect": "Allow", "Action": ["cloudtrail:*", "s3:*", "kms:*"], "Resource": "*"})
TRAIL = Target("arn:aws:cloudtrail:us-east-1:111111111111:trail/t", "workload")
GUARD = pol(
    {
        "Sid": "Guard",
        "Effect": "Deny",
        "Action": "cloudtrail:StopLogging",
        "Resource": "*",
        "Condition": {"ArnNotLike": {"aws:PrincipalArn": "arn:aws:iam::*:role/break-glass-audit"}},
    }
)


def test_scp_deny_beats_identity_allow_and_exempts_break_glass():
    d = decide("cloudtrail:StopLogging", TRAIL, ADMIN, ALLOW_ALL, GUARD)
    assert (d.allowed, "Guard" in d.why) == (False, True)
    assert decide("cloudtrail:StopLogging", TRAIL, BREAK_GLASS, ALLOW_ALL, GUARD).allowed
    assert decide("cloudtrail:UpdateTrail", TRAIL, ADMIN, ALLOW_ALL, GUARD).allowed


def test_scp_binds_the_account_root_but_identity_policies_do_not():
    assert decide("cloudtrail:UpdateTrail", TRAIL, ROOT, [], GUARD).allowed
    assert not decide("cloudtrail:StopLogging", TRAIL, ROOT, [], GUARD).allowed


def test_deny_with_a_condition_that_cannot_be_evaluated_is_not_credited():
    mfa = pol({"Effect": "Deny", "Action": "*", "Resource": "*",
               "Condition": {"Bool": {"aws:MultiFactorAuthPresent": "false"}}})
    d = decide("cloudtrail:StopLogging", TRAIL, ADMIN, ALLOW_ALL, mfa)
    assert d.allowed and "cannot evaluate" in d.why


def test_cross_account_needs_identity_and_resource_policy():
    obj = "arn:aws:s3:::archive/x"
    closed = Target(obj, "log_archive", pol())
    open_ = Target(obj, "log_archive", pol({
        "Effect": "Allow", "Principal": {"AWS": "arn:aws:iam::111111111111:root"},
        "Action": "s3:*", "Resource": "arn:aws:s3:::archive/*"}))
    assert not decide("s3:DeleteObjectVersion", closed, ADMIN, ALLOW_ALL, []).allowed
    assert decide("s3:DeleteObjectVersion", open_, ADMIN, ALLOW_ALL, []).allowed
    assert not decide("s3:DeleteObjectVersion", open_, ADMIN, [], []).allowed


def test_kms_key_deletion_never_crosses_accounts():
    key = Target("arn:aws:kms:us-east-1:222222222222:key/k", "log_archive",
                 pol({"Effect": "Allow", "Principal": "*", "Action": "kms:*", "Resource": "*"}),
                 owner_only=True)
    assert not decide("kms:ScheduleKeyDeletion", key, ADMIN, ALLOW_ALL, []).allowed


def test_unknown_resource_policy_is_reported_as_unverified():
    target = Target("arn:aws:s3:::archive/x", "log_archive", None)
    d = decide("s3:DeleteObjectVersion", target, ADMIN, ALLOW_ALL, [])
    assert d.unverified and not d.allowed


def test_a_hostile_wildcard_pattern_returns_quickly():
    start = time.monotonic()
    assert not like("*a" * 40 + "b", "a" * 2000)
    assert time.monotonic() - start < 1
    assert like("arn:aws:s3:::a[1]/*", "arn:aws:s3:::a[1]/x")
