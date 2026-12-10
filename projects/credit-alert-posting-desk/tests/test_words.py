from credit_alerts.data import FEED
from credit_alerts.pipeline import Pipeline, reconcile
from credit_alerts.words import (
    brief_facts,
    brief_template,
    check_brief,
    check_notice,
    dollars,
    facts,
    template,
)


def alerts():
    p = Pipeline()
    p.process(FEED)
    return p, {a["consumer"] + a["type"]: a for a in p.alerts.values()}


def test_dollars():
    assert dollars(2410000) == "$24,100" and dollars(18450) == "$184.50"


def test_templates_pass_their_own_checks():
    p, al = alerts()
    for a in al.values():
        assert check_notice(template(facts(a)), a) == [], a["alert_id"]
    b = brief_facts(reconcile(p, {e["event_id"] for e in FEED}))
    assert check_brief(brief_template(b), b) == []


def test_notice_rejections():
    _, al = alerts()
    a = al["C-102new_account"]
    assert check_notice("Hi Jordan, Harbor Auto Finance opened an account for $24,100.", a) == []
    assert any("numbers" in e for e in check_notice("Hi Jordan, Harbor Auto Finance opened an account for $25,000.", a))
    assert any("claims" in e for e in check_notice("Hi Jordan, Harbor Auto Finance: this is fraudulent.", a))
    assert any("another consumer" in e for e in check_notice("Hi Jordan, Harbor Auto Finance; Riley too.", a))
    assert any("what was reported" in e for e in check_notice("Hi Jordan, something happened.", a))


def test_score_notice_needs_no_subject():
    _, al = alerts()
    a = al["C-104score_change"]
    assert facts(a)["points"] == 42 and check_notice("Hi Sam, your score went down 42 points.", a) == []
    assert check_notice("Hi Sam, your score went down 40 points.", a)


def test_brief_checks():
    b = {"deliveries": 21, "distinct_events": 17, "alerts": 9, "notifications": 9, "merged": 5, "redelivered": 3,
         "held": 3, "suppressed": 1, "failed_checks": ["one_alert_per_fact"]}
    assert check_brief("21 deliveries gave 9 alerts; a fact was posted twice, stop sending.", b) == []
    assert check_brief("21 deliveries gave 9 alerts.", b)
    assert check_brief("22 deliveries gave 9 alerts; duplicate.", b)
    assert "Failed checks" in brief_template(b)
