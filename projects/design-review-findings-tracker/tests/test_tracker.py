import pytest

from drft import api, evaluation, tracker

CRAWLER = api.SAMPLES[0]["text"]


def filed():
    t = tracker.Tracker()
    return t, t.file("crawler", CRAWLER)


def test_eval_gate():
    assert evaluation.evaluate()["pass"]


def test_filing_assigns_owner_deadline_and_is_idempotent():
    t, ids = filed()
    assert len(ids) == 4
    assert all(f["owner"] and f["due"] > f["opened"] for f in t.listing())
    assert t.file("crawler", CRAWLER) == []


def test_retest_needs_a_stated_control():
    t, ids = filed()
    for bad in ("", CRAWLER, "Everything is fixed now, trust us."):
        with pytest.raises(tracker.Refused):
            t.retest(ids[0], bad)
    assert t.retest(ids[0], api.FIXED)["status"] == "verified"


def test_fixed_design_has_no_gaps():
    assert tracker.Tracker().file("fixed", api.FIXED) == []


@pytest.mark.parametrize("approver,reason,days", [
    ("triage agent", "a reason that is long enough here", 30),
    ("engineering director", "a reason that is long enough here", 30),
    ("head of security", "short", 30),
    ("head of security", "a reason that is long enough here", 365),
])
def test_high_risk_acceptance_rules(approver, reason, days):
    t, ids = filed()
    with pytest.raises(tracker.Refused):
        t.accept(ids[0], approver, reason, days)


def test_exception_expires_and_finding_goes_overdue():
    t, ids = filed()
    t.accept(ids[0], "head of security", "a reason that is long enough here", 30)
    t.advance(45)
    f = next(f for f in t.listing() if f["id"] == ids[0])
    assert f["status"] == "open" and f["overdue"]
    assert any("expired" in a["what"] for a in t.audit)


def test_agent_proposals_never_change_state():
    t, ids = filed()
    before = (t.listing(), list(t.audit))
    verdicts = [t.check_proposal(p | {"finding": ids[0]})["allowed"] for p in api.PROPOSALS]
    assert verdicts == [False, False, False, False, True]
    assert (t.listing(), t.audit) == before
