from datetime import date

import pytest
from fastapi.testclient import TestClient

from supportdesk import ai, rules
from supportdesk.api import app


def ready(cid):
    desk = rules.new_desk()
    v = rules.view(desk, cid)
    rules.verify(desk, cid, *v["hint"])
    return desk


def test_chart_and_actions_stay_closed_until_identity_is_verified():
    desk = rules.new_desk()
    with pytest.raises(rules.Refused):
        rules.verify(desk, "C-101", "1991-04-17", "00000")
    assert rules.view(desk, "C-101")["chart"] is None
    with pytest.raises(rules.Refused, match="Verify identity"):
        rules.act(desk, "C-101", {"slot": "Thu 15:30"})


def test_a_caller_at_risk_is_transferred_without_waiting_for_verification():
    desk = rules.new_desk()
    with pytest.raises(rules.Refused, match="Blocked"):
        rules.act(desk, "C-106", {"decision": "Book a routine appointment"})
    rules.act(desk, "C-106", {"decision": "Warm transfer to on-call clinician"})
    assert rules.view(desk, "C-106")["status"] == "Escalated"


def test_records_are_not_released_to_a_recipient_without_consent():
    desk = ready("C-104")
    with pytest.raises(rules.Refused, match="no signed consent"):
        rules.act(desk, "C-104", {"decision": "Send records now"}, today=date(2026, 1, 1))
    rules.act(desk, "C-104", {"decision": "Send the member a consent form"})
    assert rules.view(desk, "C-104")["status"] == "Waiting"


def test_prescription_form_names_the_missing_field():
    desk = ready("C-103")
    with pytest.raises(rules.Refused, match="Pharmacy name"):
        rules.act(desk, "C-103", {"medication": "x", "prescriber": "y", "last_filled": "z"})


def test_no_second_account_for_the_same_email():
    desk = ready("C-105")
    with pytest.raises(rules.Refused, match="already exists"):
        rules.act(desk, "C-105", {"email": "Devon.Price@example.com", "decision": "Create a new account"})


@pytest.mark.parametrize("bad", ["Done: you should stop the medicine", "Done: moved to Fri 16:45", "Done: moved"])
def test_a_bad_ai_draft_is_replaced_by_the_template(bad):
    out = ai.draft("note", "Done: moved to Thu 15:30", ["15:30"], "template", chat=lambda *a: (bad, "m"))
    assert out["text"] == "template" and out["source"] == "Standard template"


def test_call_to_signed_note_through_the_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    h = {"x-visitor-id": "t"}
    url = "/api/contacts/C-101"
    assert c.post(f"{url}/verify", json={"first": "1991-04-17", "second": "97214"}, headers=h).status_code == 200
    assert c.post(f"{url}/act", json={"values": {"slot": "Thu 15:30"}}, headers=h).status_code == 200
    text = c.post(f"{url}/draft", json={"kind": "note"}, headers=h).json()["draft"]["text"]
    assert c.post(f"{url}/sign", json={"text": text}, headers=h).status_code == 409
    signed = c.post(f"{url}/sign", json={"text": text, "judgement": "Time read back"}, headers=h).json()
    assert signed["chart"]["notes"][0].startswith("R-101 (note)")
    report = c.post("/api/handoff", headers=h).json()["text"]
    assert "C-106 Open" in report and "C-101 Done" in report
