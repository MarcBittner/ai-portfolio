import json

import pytest
from fastapi.testclient import TestClient

from pipeconsole import engine, llm
from pipeconsole.api import app

client = TestClient(app)


def test_eval_passes_every_labelled_case():
    report = engine.evaluate()
    assert report["passed"] == report["total"] == 5


def test_renamed_money_field_is_traced_to_its_readers():
    a = engine.assess(engine.BY_ID["membership-events"])
    assert a["contract"]["broken"] == 2
    assert a["contract"]["breaks"][0]["field"] == "amount_cents"
    assert "payout batch" in a["contract"]["breaks"][0]["readers"]


@pytest.mark.parametrize("value", ["500", True, 5.0])
def test_wrong_type_breaks_the_contract(value):
    rule = {"n": {"type": "integer", "required": True}}
    assert engine.check_contract(rule, {}, [{"n": value}])["broken"] == 1


def test_more_consumers_is_not_offered_when_partitions_are_full():
    assert engine.assess(engine.BY_ID["live-viewership"])["fixes"] == ["add_partitions"]


@pytest.mark.parametrize("reply,why", [
    ("no json here", "not JSON"),
    (json.dumps({"note": "Add consumers.", "action": "scale_consumers"}), "do not allow"),
    (json.dumps({"note": "We lose 987654 events.", "action": "add_partitions"}), "not in the facts"),
])
def test_bad_model_drafts_are_rejected(monkeypatch, reply, why):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": reply, "tier": "t", "model": "m", "label": ""})
    out = engine.explain(engine.assess(engine.BY_ID["live-viewership"]))
    assert why in out["source"] and out["action"] == "add_partitions"


def test_good_model_draft_is_used(monkeypatch):
    reply = json.dumps({"note": "Viewership is 300 seconds behind.", "action": "add_partitions"})
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": reply, "tier": "free", "model": "m", "label": ""})
    out = engine.explain(engine.assess(engine.BY_ID["live-viewership"]))
    assert out["note"].startswith("Viewership") and "checked by code" in out["source"]


def test_without_a_model_the_page_still_answers(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/pipelines/membership-events/explain")
    assert r.status_code == 200 and "did not answer" in r.json()["source"]


def test_api_and_approval_gate():
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/api/pipelines").json()["pipelines"]) == 5
    assert client.get("/").status_code == 200
    assert client.get("/api/pipelines/nope").status_code == 404
    bad = client.post("/api/pipelines/live-viewership/decide", json={"action": "scale_consumers", "approve": True})
    assert bad.status_code == 409
    ok = client.post("/api/pipelines/live-viewership/decide", json={"action": "add_partitions", "approve": True})
    assert "simulated" in ok.json()["entry"]["effect"]
    fixed = client.post("/api/pipelines/membership-events/check", json={"events": [1]})
    assert fixed.json()["contract"]["broken"] == 1
