from fastapi.testclient import TestClient

from rag_steps.api import app

c = TestClient(app)


def test_pages_and_api():
    assert c.get("/health").json()["status"] == "ok"
    assert "step scorecard" in c.get("/").text
    assert c.get("/api/gate/v2-cheap").json()["decision"] == "block"
    assert c.get("/api/runs/v1-prod/q28").json()["first_failed_step"] == "plan"
    assert c.get("/api/gate/nope").status_code == 404
    assert c.get("/api/runs/v1-prod/q99").status_code == 404


def test_metrics_cover_each_step():
    text = c.get("/metrics").text
    assert 'rag_step_pass_ratio{version="v1-prod",step="generate"}' in text


def test_live_without_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = c.post("/api/live", json={"version": "v1-prod", "question_id": "q01"}).json()
    assert d["tier"] == "offline" and d["states_fact"] is None
