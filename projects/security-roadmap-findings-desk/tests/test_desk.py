import pytest
from fastapi.testclient import TestClient

from secdesk import triage
from secdesk.api import app, desk
from secdesk.core import Refused


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    desk.reset()


def test_capacity_changes_what_is_funded():
    none, some, all_ = desk.plan(0), desk.plan(24), desk.plan(60)
    assert not none["funded"] and none["planned"] == 0
    assert some["used"] <= 24 and some["uncovered"]
    assert all_["planned"] == all_["total"] and all_["uncovered"] == []


def test_closure_needs_an_owner_and_an_independent_retest():
    with pytest.raises(Refused, match="owner"):
        desk.ship("PT-101")
    desk.assign("PT-101", "S. Haddad")
    desk.ship("PT-101")
    with pytest.raises(Refused, match="cannot retest"):
        desk.retest("PT-101", "S. Haddad", True)
    desk.retest("PT-101", "External tester", False)
    assert desk.get("PT-101")["state"] == "in_progress"
    desk.ship("PT-101")
    desk.retest("PT-101", "T. Nguyen", True)
    assert desk.get("PT-101")["state"] == "verified_closed"


def test_risk_acceptance_is_limited():
    with pytest.raises(Refused, match="cannot accept"):
        desk.accept_risk("PT-106", "Security director", "compensating control in place", 60)
    with pytest.raises(Refused, match="critical"):
        desk.accept_risk("PT-101", "VP Engineering", "compensating control in place", 60)
    desk.accept_risk("PT-106", "VP Engineering", "compensating control in place", 60)
    assert desk.get("PT-106")["state"] == "risk_accepted"


@pytest.mark.parametrize("fid", ["PT-101", "PT-102", "PT-103", "PT-104"])
def test_nothing_personal_or_secret_is_sent(fid):
    sent, removed = triage.outbound(desk.get(fid))
    assert removed
    for leak in ("@northfield", "@lakeview", "Jordan", "STU-0", "AKIA", "eyJ"):
        assert leak not in sent


def test_a_model_that_downgrades_and_invents_is_flagged_and_needs_a_reason(monkeypatch):
    bad = {"severity": "low", "fix": "Ignore it.", "retest": "None.", "quote": "not in the finding"}
    monkeypatch.setattr(triage, "ask_model", lambda *a: (bad, "Written by a language model (test)"))
    d = triage.draft(desk, "PT-101")
    assert [c["ok"] for c in d["checks"]] == [False, False, True]
    assert desk.get("PT-101")["severity"] == "critical"
    with pytest.raises(Refused, match="check failed"):
        triage.decide(desk, "PT-101", "R. Okafor", True, "")
    triage.decide(desk, "PT-101", "R. Okafor", False, "wrong")
    assert desk.get("PT-101")["severity"] == "critical"


def test_api_without_a_model_uses_the_labelled_playbook():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert c.post("/api/findings/PT-101/draft", json={}).status_code == 200
    d = c.get("/api/state").json()["drafts"]["PT-101"]
    assert "not a model" in d["source"] and all(x["ok"] for x in d["checks"])
    assert c.post("/api/findings/PT-101/decide", json={"reviewer": "R. Okafor"}).status_code == 200
    r = c.post("/api/findings/PT-101/ship", json={})
    assert r.status_code == 409 and "owner" in r.json()["detail"]
