import time

import pytest
from fastapi.testclient import TestClient

from sqa import api, gateway, store


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "PATH", str(tmp_path / "t.sqlite"))
    store.init(reset=True)
    return TestClient(api.app)


def _ask_model(client, question):
    first = client.post("/api/ask", json={"question": question, "use_model": True}).json()
    if "job" not in first:
        return first
    for _ in range(300):
        out = client.get(f"/api/draft/{first['job']}").json()
        if out["state"] == "done":
            return out["result"]
        time.sleep(0.01)
    raise AssertionError("model job did not finish")


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Security questionnaire agent" in client.get("/").text


def test_run_sample_statuses(client):
    rows = client.post("/api/run-sample").json()
    by = {r["id"]: r for r in rows}
    assert len(rows) == 12
    assert by["q1"]["status"] == "answered" and by["q1"]["evidence"]
    assert by["q11"]["status"] == "abstain" and by["q12"]["status"] == "abstain"
    assert by["q9"]["status"] == "needs_review"
    assert all(r["answer"] == "" for r in rows if r["status"] == "abstain")
    queued = {i["question"] for i in client.get("/api/queue").json()["open"]}
    assert "Do you hold FedRAMP High authorization?" in queued


def test_correction_is_audited_and_reused(client):
    client.post("/api/run-sample")
    item = next(i for i in client.get("/api/queue").json()["open"] if "FedRAMP" in i["question"])
    r = client.post(f"/api/queue/{item['id']}/resolve",
                    json={"action": "correct", "text": "We do not hold FedRAMP authorization."})
    assert r.status_code == 200
    audit = client.get("/api/queue").json()["audit"]
    assert audit[0]["action"] == "correct" and audit[0]["after"] == "We do not hold FedRAMP authorization."
    again = client.post("/api/ask", json={"question": "Do you hold FedRAMP High authorization?"}).json()
    assert again["status"] == "answered"
    assert again["answer"] == "We do not hold FedRAMP authorization."
    assert client.post(f"/api/queue/{item['id']}/resolve", json={"action": "reject"}).status_code == 404


def test_validation(client):
    assert client.post("/api/ask", json={"question": "x"}).status_code == 422
    assert client.post("/api/ask", json={"question": "y" * 400}).status_code == 422
    assert client.post("/api/queue/1/resolve", json={"action": "delete"}).status_code == 422
    assert client.post("/api/queue/1/resolve", json={"action": "correct", "text": ""}).status_code == 422


def test_model_draft_is_checked_and_labelled(client, monkeypatch):
    def fake(system, prompt, visitor="", max_tokens=90):
        return {"text": "Customers are told within 72 hours [E1].", "tier": "fallback",
                "label": "small CPU model", "model": "qwen", "ms": 5}
    monkeypatch.setattr(gateway, "chat", fake)
    q = "How soon after confirming a security incident do you notify affected customers?"
    r = _ask_model(client, q)
    assert r["drafted_by"] == "model (fallback)" and r["model"]["verified"] is True

    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "Within 12 hours [E1].", "tier": "live",
                                                          "label": "", "model": "m", "ms": 1})
    r = _ask_model(client, q)
    assert r["drafted_by"] == "extractive (offline)" and r["model"]["verified"] is False
    assert "72 hours" in r["answer"]


def test_model_is_not_called_for_abstained_question(client, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("gateway must not be called")
    monkeypatch.setattr(gateway, "chat", boom)
    r = client.post("/api/ask", json={"question": "Do you hold FedRAMP High authorization?", "use_model": True}).json()
    assert r["status"] == "abstain" and r["model"] is None


def test_gateway_offline_tier_is_labelled(client, monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": "[offline]", "tier": "offline", "label": "",
                                                          "model": "", "ms": 1})
    q = "How soon after confirming a security incident do you notify affected customers?"
    r = _ask_model(client, q)
    assert r["model"]["tier"] == "offline" and r["drafted_by"] == "extractive (offline)"
    assert any("offline tier" in n for n in r["notes"])


def test_gateway_failure_keeps_extractive_answer(client, monkeypatch):
    def fail(*a, **k):
        raise RuntimeError("gateway unreachable (URLError)")
    monkeypatch.setattr(gateway, "chat", fail)
    r = _ask_model(client, "How soon after confirming a security incident do you notify affected customers?")
    assert r["status"] == "answered" and "72 hours" in r["answer"]
    assert any("Model not used" in n for n in r["notes"])


def test_eval_endpoint(client):
    e = client.get("/api/eval").json()
    assert e["gate"]["pass"] is True and "hybrid+gate" in e["configs"]
