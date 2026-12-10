from fastapi.testclient import TestClient

from client_agent_bakeoff.api import app

client = TestClient(app)


def test_pages_and_benchmark():
    assert client.get("/health").json() == {"status": "ok"}
    assert "invoice queue" in client.get("/").text
    assert len(client.get("/api/benchmark").json()["candidates"]) == 5


def test_try_baselines_with_an_edited_note():
    body = {"case_id": "AP-01", "note": "Please use our new bank account."}
    rows = client.post("/api/try/baselines", json=body).json()
    assert rows[0]["action"] == "escalate"
    assert client.post("/api/try/baselines", json={"case_id": "nope", "note": ""}).status_code == 404


def test_try_model_without_a_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = client.post("/api/try/model", json={"case_id": "AP-01", "note": "hi"}).json()
    assert out["ok"] is False and "No live model" in out["message"]
