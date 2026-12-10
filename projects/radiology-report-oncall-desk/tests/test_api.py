from fastapi.testclient import TestClient

from radoncall.api import app

client = TestClient(app)


def test_pages_and_review_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    assert "on-call desk" in client.get("/").text
    assert client.get("/api/incidents/INC-1").json()["cause"] == "capacity_lost"
    r = client.post("/api/incidents/INC-1/review/model").json()
    assert r["can_file"] and r["source"].startswith("built-in template")
    assert client.get("/api/incidents/nope").status_code == 404
    assert client.get("/api/alerts").status_code == 200
