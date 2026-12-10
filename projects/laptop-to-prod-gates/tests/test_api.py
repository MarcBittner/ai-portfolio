from fastapi.testclient import TestClient

from promogates.api import app

client = TestClient(app)


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    assert "Will it ship?" in client.get("/").text
    sample = client.get("/api/samples").json()[0]
    body = {"files": sample["files"], "target": "prod"}
    assert client.post("/api/check", json=body).json()["passed"] is False
    assert client.post("/api/explain", json=body).json()["tier"] == "offline"
    assert client.post("/api/promote", json=body | {"approver": "lee"}).json()["promoted"] is False
    assert client.get("/api/eval").json()["passed"]


def test_bad_input():
    assert client.post("/api/check", json={"files": {}, "target": "prod"}).status_code == 422
    assert client.post("/api/check", json={"files": {}, "target": "moon"}).status_code == 422
    assert client.post("/api/check", content=b"x" * 50_000).status_code == 413
