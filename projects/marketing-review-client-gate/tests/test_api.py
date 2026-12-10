from fastapi.testclient import TestClient

from reviewgate.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert "per-client release gate" in client.get("/").text


def test_gate_and_review():
    assert client.post("/api/gate/prompt-13").json()["ship"] is False
    assert client.post("/api/gate/prompt-12").status_code == 404
    r = client.post("/api/review", json={"client": "bluepeak", "text": "A risk-free fund for everyone."})
    assert [f["rule"] for f in r.json()["findings"]] == ["GUARANTEE"]


def test_model_review_without_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/model-review", json={"client": "calder", "text": "Fund III gross IRR was strong."})
    assert r.json()["available"] is False


def test_unknown_client():
    assert client.post("/api/review", json={"client": "nobody", "text": "x" * 20}).status_code == 404
