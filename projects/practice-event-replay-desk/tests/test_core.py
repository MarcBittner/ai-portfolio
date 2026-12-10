import pytest
from fastapi.testclient import TestClient

from practicedesk import day, evaluate, llm, mapping, pipeline
from practicedesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_eval_all_pass():
    out = evaluate.run()
    assert out["passed"] == out["total"], out["rows"]


def test_naive_consumer_gets_money_wrong():
    rows = {r["appt"]: r["kind"] for r in pipeline.reconcile(pipeline.naive(day.events()))}
    assert rows["A01"] == "over-posted"
    assert rows["A02"] == "over-posted"
    assert rows["A03"] == "over-posted"
    assert rows["A05"] == "not posted"


def test_hardened_only_misses_the_dead_letters():
    s = pipeline.hardened(day.events())
    assert {r["appt"] for r in pipeline.reconcile(s)} == day.NEW_SHAPE
    assert {e.appt for e, _ in s.dead} == day.NEW_SHAPE
    assert s.flags == [day.CANCELLED_BUT_CHARGED]
    assert not any(s.held.values())


def test_proposal_without_a_model_is_labelled():
    out = mapping.propose()
    assert out["source"] == "fixed rules" and out["check"]["accepted"]


def test_wrong_model_answer_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer('{"path":"fee.minor_units","multiply":1}', "free", "m", 1, 1))
    out = mapping.propose()
    assert out["source"] == "fixed rules" and "disagree" in out["model"]["rejected"]


@pytest.mark.parametrize("text", ["no json", '{"path": 4, "multiply": "x"}', '{"path":"amount.minor_units","multiply":1e999}'])
def test_junk_model_answer_does_not_crash(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer(text, "free", "m", 1, 1))
    assert mapping.propose()["source"] == "fixed rules"


def test_replay_gate():
    bad = client.post("/api/replay", json={"path": "amount.decimal", "multiply": 1, "approver": "lead"})
    assert bad.status_code == 409
    good = client.post("/api/replay", json={"path": "amount.minor_units", "multiply": 1, "approver": "lead"}).json()
    assert good["after"]["wrong_balances"] == 0 and good["second_replay_changed"] == 0 and good["changed"] == 4
    assert good["needs_person"][0]["appt"] == day.CANCELLED_BUT_CHARGED


def test_pages():
    assert client.get("/health").json()["ok"]
    assert "replay desk" in client.get("/").text.lower()
    assert client.get("/api/day").json()["hardened"]["dead_letters"] == 4
    assert client.post("/api/check", json={"path": "amount.minor_units", "multiply": 1}).json()["plan"]["rollback"]
