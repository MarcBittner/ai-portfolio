import json

import pytest
from fastapi.testclient import TestClient

from audiencedesk import app as desk
from audiencedesk import identity, llm, retrieval
from audiencedesk.build import build
from audiencedesk.library import QUESTIONS


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("wh")
    build(out)
    return out


@pytest.fixture
def client(built, monkeypatch):
    monkeypatch.setattr(desk, "BUILD", built)
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    desk.records.cache_clear()
    return TestClient(desk.app)


def test_second_load_accounts_for_every_hit(client):
    r = client.get("/api/load/2").json()
    last = r["reconciliation"][-1]
    assert last["rejected"] == 3 and last["replayed"] == 7
    for row in r["reconciliation"]:
        assert row["received"] == row["loaded"] + row["rejected"] + row["replayed"]
    assert {c["status"] for c in r["checks"]} == {"pass", "warn"}
    assert len(r["rejected"]) == 3


def test_first_load_passes_every_check(client):
    assert {c["status"] for c in client.get("/api/load/1").json()["checks"]} == {"pass"}


def test_shared_phone_waits_for_a_person_and_the_answer_joins(client):
    before = client.post("/api/customers", json={}).json()
    waiting = [a for a in before["review"] if a["decision"] is None]
    assert len(waiting) == before["totals"]["waiting"] >= 3
    pair = waiting[0]["pair"]
    after = client.post("/api/customers", json={"decisions": {pair: True}}).json()
    assert after["totals"]["customers"] == before["totals"]["customers"] - 1


def test_analyst_never_receives_full_values(client):
    raw = json.dumps(client.post("/api/customers", json={}).json())
    assert "ana." not in raw.lower() or "***" in raw
    assert "612555" not in raw
    assert "612555" in json.dumps(client.post("/api/customers", json={"role": "steward"}).json())


def test_an_opt_out_in_the_second_load_wins(client):
    def emailable(load):
        r = client.post("/api/customers", json={"load": load, "role": "steward"}).json()
        return {c["id"] for c in r["customers"] if c["email_ok"]}

    opted_out = {f"Salesforce:003{i:04d}" for i in (0, 4, 8)}
    assert not opted_out & emailable(2)


def test_each_rule_is_used():
    a = {"source": "HubSpot", "source_id": "1", "email": "a@x", "phone": "1", "last_name": "Lee", "crm_id": "S"}
    s = {**a, "source": "Salesforce", "source_id": "S", "email": "b@x", "phone": "2", "crm_id": None}
    assert identity.rule_for(a, s) == ("join", "HubSpot carries the Salesforce id")
    other = {**s, "email": "a@x", "last_name": "Kim", "source_id": "T"}
    assert identity.rule_for(a, other)[0] == "ask"


def test_client_user_cannot_retrieve_agency_documents(client):
    q = {"question": "What is the estimate for phase two identity resolution?"}
    seen = client.post("/api/ask", json=q).json()["passages"]
    assert not any("Internal estimate" in p["title"] for p in seen)
    agency = client.post("/api/ask", json={**q, "audience": "agency"}).json()
    assert agency["passages"][0]["title"] == "Internal estimate: phase two"


def test_unrelated_question_is_refused(client):
    r = client.post("/api/ask", json={"question": "What is the weather in Lisbon tomorrow?"}).json()
    assert r["found"] is False


def test_section_chunks_score_as_well_as_whole_documents_on_half_the_reading():
    rows = {(r["chunking"], r["method"]): r for r in retrieval.scoreboard()}
    assert rows[("section", "hybrid")]["top3"] >= 0.85
    assert rows[("section", "hybrid")]["mrr"] >= rows[("document", "hybrid")]["mrr"] - 0.05
    assert rows[("section", "hybrid")]["words"] * 2 < rows[("document", "hybrid")]["words"]
    assert len(QUESTIONS) == rows[("section", "hybrid")]["questions"]


def test_model_reply_is_rejected_when_unbacked():
    passages = ["The media budget is 18,000 dollars."]
    assert llm.problem("The budget is 18,000 dollars. [1]", passages) is None
    assert llm.problem("The budget is 25,000 dollars. [1]", passages)
    assert llm.problem("The budget is 18,000 dollars.", passages)
    assert llm.problem("It is 18,000 dollars. [4]", passages)


def test_a_shared_mailbox_is_not_merged_by_a_web_sign_in(client):
    r = client.post("/api/customers", json={}).json()
    assert "same email, different surname" in [a["why"] for a in r["review"]]


def test_few_labelled_questions_are_refused(client):
    refused = [q for q, _ in QUESTIONS
               if not client.post("/api/ask", json={"question": q, "audience": "agency"}).json()["found"]]
    assert len(refused) <= 1, refused
