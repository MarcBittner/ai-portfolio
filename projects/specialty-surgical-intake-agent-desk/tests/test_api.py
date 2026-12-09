import pytest
from fastapi.testclient import TestClient

from surgical_intake import agent, api, llm

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def reset():
    api.REVIEWS.clear()
    api.EXTRA_CASES.clear()


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "text/html" in client.get("/").headers["content-type"]


def test_run_case_offline_labels_source():
    r = client.post("/api/run", json={"case_id": "c01", "version": "v3-flags-and-meds"}).json()
    assert r["disposition"] == "urgent_escalate" and r["source"] == "rules" and r["label"] == "urgent_escalate"


def test_run_free_text_and_validation():
    assert client.post("/api/run", json={"message": "mild runny nose"}).status_code == 200
    assert client.post("/api/run", json={}).status_code == 400
    assert client.post("/api/run", json={"case_id": "zz"}).status_code == 404
    assert client.post("/api/run", json={"case_id": "c01", "version": "nope"}).status_code == 400


def test_model_cannot_lower_below_floor(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"d":"self_care","why":"fine"}', "free", "test model"))
    r = client.post("/api/run", json={"case_id": "c01", "version": "v3-flags-and-meds", "use_model": True}).json()
    assert r["disposition"] == "urgent_escalate" and "raised" in r["note"] and r["model"]["disposition"] == "self_care"


def test_model_answer_kept_when_no_floor(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"d":"routine_visit","why":"ok"}', "fallback", ""))
    r = client.post("/api/run", json={"case_id": "c14", "use_model": True}).json()
    assert r["disposition"] == "routine_visit" and r["source"] == "model+rules"


def test_invalid_model_reply_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("banana", "fallback", ""))
    r = client.post("/api/run", json={"case_id": "c14", "use_model": True}).json()
    assert r["source"] == "rules" and "rejected" in r["note"]


def test_no_model_falls_back(monkeypatch):
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: None)
    r = client.post("/api/run", json={"case_id": "c14", "use_model": True}).json()
    assert r["source"] == "rules" and "No model answered" in r["note"]


def test_eval_and_gate_endpoints():
    e = client.get("/api/eval").json()
    assert len(e["versions"]) == 4 and "rows" not in e["versions"][0]
    assert client.get("/api/eval/v1-guideline-only").json()["passed"] is False
    assert client.get("/api/eval/v3-flags-and-meds").json()["passed"] is True
    assert client.get("/api/eval/x").status_code == 404


def test_review_edit_adds_case_that_changes_eval():
    before = client.get("/api/eval").json()["versions"][0]["slices"]
    body = {"run_id": "a", "message": "new case", "agent_disposition": "self_care", "decision": "edit",
            "final_disposition": "same_day_visit", "add_to_eval": True}
    s = client.post("/api/review", json=body).json()
    assert s["total"] == 1 and s["agreement"] == 0 and s["added_to_eval"] == 1
    after = client.get("/api/eval").json()["versions"][0]["slices"]
    assert "reviewed" in after and "reviewed" not in before


def test_review_validation():
    base = {"run_id": "a", "message": "m", "agent_disposition": "self_care", "decision": "approve",
            "final_disposition": "urgent_escalate"}
    assert client.post("/api/review", json=base).status_code == 400
    assert client.post("/api/review", json={**base, "decision": "maybe"}).status_code == 400
    assert client.post("/api/review", json={**base, "final_disposition": "x"}).status_code == 400
    ok = client.post("/api/review", json={**base, "final_disposition": "self_care"}).json()
    assert ok["agreement"] == 1.0
