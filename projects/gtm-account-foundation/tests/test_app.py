import json

import pytest
from fastapi.testclient import TestClient

from gtmfoundation import ask
from gtmfoundation.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def view() -> dict:
    return client.get("/api/foundation").json()


def test_one_row_per_account_and_unsafe_records_wait():
    d = view()
    assert len(d["accounts"]) == 24
    assert {q["record_id"] for q in d["queue"]} == {"I-90", "I-91", "F-90"}
    assert {m["matched_by"] for m in d["matched"]} == {"website", "name", "unmatched"}


def test_a_person_resolves_a_match_once():
    body = {"record_id": "I-90", "crm_id": "C008"}
    assert client.post("/api/match", json=body).status_code == 200
    assert "I-90" not in {q["record_id"] for q in view()["queue"]}
    assert client.post("/api/match", json=body).status_code == 409


def test_changed_vendor_file_is_quarantined_and_old_data_stays():
    before = view()["accounts"]
    result = client.post("/api/load", json={"kind": "broken"}).json()
    assert result["status"] == "quarantined"
    assert len(result["problems"]) == 3
    assert view()["accounts"] == before
    assert client.post("/api/load", json={"kind": "good"}).json()["status"] == "loaded"
    assert view()["accounts"] != before


def test_answer_test_has_no_wrong_answers():
    score = client.post("/api/answer-test").json()
    assert (score["correct"], score["refused"], score["wrong"]) == (5, 4, 0)


def test_model_plan_cannot_leave_the_catalog(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(ask, "model_plan", lambda q: {"metric": "arr; DROP TABLE contacts"})
    reply = client.post("/api/ask", json={"question": "ARR please"}).json()
    assert reply["answered"] is False
    monkeypatch.setattr(ask, "model_plan", lambda q: {"metric": "arr", "filters": {"region": "x' OR 1=1"}})
    assert client.post("/api/ask", json={"question": "ARR please"}).json()["answered"] is False


def test_unreachable_model_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    reply = client.post("/api/ask", json={"question": "ARR by region"}).json()
    assert reply["answered"] and reply["planner"] == "built-in rules (model unavailable)"


def test_masking_and_grants_follow_the_policy_file():
    marketing = client.get("/api/access?role=marketing_analyst").json()
    assert marketing["sample"]["contacts"][0]["email"] == "masked"
    assert marketing["sample"]["subscriptions"] is None
    finance = client.get("/api/access?role=finance").json()
    assert finance["sample"]["contacts"] is None
    assert isinstance(finance["sample"]["subscriptions"][0]["arr"], int)


def test_nobody_approves_their_own_change_and_it_is_logged():
    own = client.post("/api/changes/1/approve", json={"who": "Ana"})
    assert own.status_code == 403 and "Segregation" in own.json()["detail"]
    assert client.post("/api/changes/1/approve", json={"who": "Dev"}).status_code == 403
    assert client.post("/api/changes/1/approve", json={"who": "Ben"}).json()["decided_by"] == "Ben"
    trail = client.get("/api/access").json()
    assert trail["broken_at"] is None
    assert "blocked from approving" in json.dumps(trail["audit"])


def test_edited_audit_entry_breaks_the_chain():
    from gtmfoundation.access import Ledger

    ledger = Ledger()
    ledger.add("Ana", "one")
    ledger.add("Ben", "two")
    ledger.entries[0]["what"] = "changed"
    assert ledger.broken_at() == 1
