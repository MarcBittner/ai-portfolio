from fastapi.testclient import TestClient

from firstline.api import app

client = TestClient(app)


def test_pages_and_respond_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    assert "first responder" in client.get("/").text
    r = client.post("/api/respond", json={"incident": "page-101", "use_model": True}).json()
    assert r["cause"] == "bad_deploy"
    assert r["model_calls"][0]["ok"] is False
    assert client.post("/api/respond", json={"incident": "nope"}).status_code == 404
