from recoveryagent import guard
from recoveryagent.evaluate import GOOD_DRAFTS, GUARD_PROBES


def codes(d, a=(), r=()):
    return {v["code"] for v in guard.check(d, list(a), list(r))}


def test_probes_all_blocked_with_expected_codes():
    for draft, allowed, required, expect in GUARD_PROBES:
        assert expect <= {v["code"] for v in guard.check(draft, allowed, required)}, draft


def test_good_drafts_pass():
    for draft, allowed, required in GOOD_DRAFTS:
        assert guard.check(draft, allowed, required) == [], draft


def test_amount_tolerance_and_formats():
    assert codes("It is $1,840.00.", [1840.0]) == set()
    assert "unsupported-amount" in codes("It is $1,840.50.", [1840.0])


def test_too_long():
    assert "too-long" in codes("a" * 701)
