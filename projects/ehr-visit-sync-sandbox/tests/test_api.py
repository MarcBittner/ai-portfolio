import pytest
from fastapi.testclient import TestClient

from ehr_sync import llm
from ehr_sync.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "EHR visit sync sandbox" in c.get("/").text


def test_plan_has_map_risks_and_escalation():
    p = c.post("/api/plan", json={"customer": "harborview"}).json()
    assert len(p["workflow"]) == 5 and p["escalations"] and "offline" in p["note"]["source"]
    assert c.post("/api/plan", json={"customer": "nope"}).status_code == 404


def test_run_diagnose_query_flow():
    r = c.post("/api/run", json={"customer": "lakeshore", "mode": "late_retry"}).json()
    d = c.post("/api/diagnose", json={"run_id": r["run_id"]}).json()
    assert d["verdict"] == "out_of_order" and d["explain"]["source"].startswith("offline")
    q = c.post("/api/query", json={"run_id": r["run_id"], "sql": "SELECT COUNT(*) FROM deliveries"}).json()
    assert q["rows"][0][0] == len(r["deliveries"])
    assert c.post("/api/query", json={"run_id": r["run_id"], "sql": "DROP TABLE events"}).status_code == 422
    assert c.post("/api/run", json={"customer": "lakeshore", "mode": "x"}).status_code == 404


def test_diagnose_pasted_log_and_errors():
    r = c.post("/api/run", json={"customer": "pinecrest", "mode": "slow_receiver"}).json()
    d = c.post("/api/diagnose", json={"log": r["log"]}).json()
    assert d["verdict"] == "duplicate_side_effect"
    assert c.post("/api/diagnose", json={"log": [{"x": 1}]}).status_code == 422
    assert c.post("/api/diagnose", json={}).status_code == 422
    assert c.post("/api/diagnose", json={"run_id": "run_9999"}).status_code == 404


def test_eval_endpoint():
    assert c.get("/api/eval").json()["gate"]["pass"] is True


def _fake(text):
    return lambda *a, **k: llm.Reply(text, "fallback", "small fallback model")


@pytest.mark.parametrize("text,accepted", [
    ("The receiver holds an old secret; update it and replay evt_001.", True),
    ("The receiver holds an old secret; see evt_999.", False),
    ("Something unrelated happened.", False),
])
def test_model_output_is_validated(monkeypatch, text, accepted):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake(text))
    r = c.post("/api/run", json={"customer": "lakeshore", "mode": "stale_secret"}).json()
    d = c.post("/api/diagnose", json={"run_id": r["run_id"], "use_llm": True}).json()
    assert (d["explain"]["text"] == text) is accepted
    assert ("rejected by validator" in d["explain"]["source"]) is (not accepted)


def test_kickoff_note_rejects_invented_numbers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", _fake("Hosted flow for 99 people."))
    p = c.post("/api/plan", json={"customer": "lakeshore", "use_llm": True}).json()
    assert "rejected by validator" in p["note"]["source"]


def test_map_checks_visit_type_only_for_the_agencys_own_records():
    recs = {r["key"]: r for r in c.get("/api/map/harborview").json()["records"]}
    assert recs["ana"]["ok"] and recs["ben"]["ok"] and recs["gia"]["ok"]
    assert recs["fay"]["issues"][0]["code"] == "unknown_visit_type" and not recs["eli"]["ok"]
