from datetime import date

import pytest

from buildout import evalrun, feed
from buildout.model import oversub, power, site_ready, slack_days
from buildout.planner import Session, State


@pytest.fixture
def st() -> State:
    return State.fresh()


def site(st, sid):
    return next(s for s in st.sites if s.id == sid)


def test_schedule_numbers_exact(st):
    fra = site(st, "fra1")
    assert site_ready(fra, st.pos) == date(2026, 4, 26)
    assert slack_days(fra, st.pos) == -6
    assert slack_days(site(st, "sin1"), st.pos) == 29
    assert slack_days(site(st, "iad2"), st.pos) == 12


def test_feed_slips_come_from_code_not_labels(st):
    slips = {p.id: p.slip_days for p in st.pos if p.slip_days}
    assert slips == {"PO-2203": 36, "PO-2207": 5}


def test_power_and_oversub_numbers_exact(st):
    assert power(site(st, "sin1"), st.racks) == {
        "load_kw": 58, "feed_kw": 70, "limit_kw": 56.0, "util": 1.036, "over_kw": 2.0}
    assert oversub(next(r for r in st.racks if r.id == "iad2-r03")) == 5.0


def test_findings_are_the_five_seeded_problems(st):
    assert {f["id"] for f in st.findings()} == evalrun.KEY_FINDINGS


def test_plan_clears_every_finding_and_matches_key():
    r = evalrun.run()
    assert evalrun.check(r) == []
    assert r["fix_match"] == 1.0 and r["residual_findings"] == 0


def test_apply_needs_approval():
    s = Session()
    s.analyze()
    with pytest.raises(PermissionError, match="approval is required"):
        s.apply("C1")
    s.approve("C1")
    s.apply("C1")
    assert s.changes["C1"].status == "applied"
    assert "schedule-slip" not in {f["id"] for f in s.state.findings()}
    assert [a["action"] for a in s.audit][-2:] == ["approve", "apply (simulated)"]


def test_oversized_change_is_blocked_and_cannot_be_approved():
    s = Session()
    open_ids = [p.id for p in s.state.pos if not p.delivered]
    c = s.propose(open_ids)
    assert not c.blast["ok"] and c.blast["capex_pct"] == 100.0
    with pytest.raises(PermissionError, match="blast-radius gate"):
        s.approve(c.id)


def test_cannot_resource_delivered_order():
    with pytest.raises(ValueError):
        Session().propose(["PO-2201"])


def test_second_apply_is_refused():
    s = Session()
    s.analyze()
    s.approve("C2")
    s.apply("C2")
    with pytest.raises(PermissionError):
        s.apply("C2")


def test_rules_classifier_negation_and_known_miss():
    assert feed.classify_rules("no delay expected, arriving as planned") == "ok"
    assert feed.classify_rules("customs hold at origin") == "delay"
    assert feed.classify_rules("crates reached the dock two weeks later than quoted") == "info"


def test_parse_labels_rejects_partial_or_unknown():
    full = "\n".join(f"{m.id}: ok" for m in feed.FEED)
    assert feed.parse_labels(full) is not None
    assert feed.parse_labels("1: ok\n2: delay") is None
    assert feed.parse_labels(full.replace("9: ok", "9: maybe")) is None
