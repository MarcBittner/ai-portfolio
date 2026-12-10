from fastapi.testclient import TestClient

from promotion_check.app import app

client = TestClient(app)


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["status"] == "ok"
    assert "Government region promotion check" in client.get("/").text
    verdicts = [s["verdict"] for s in client.get("/api/scenarios").json()]
    assert verdicts == ["BLOCKED", "BLOCKED", "READY"]
    assert client.post("/api/scenarios/first-deploy/fix").json()["result"]["verdict"] == "READY"
    assert client.post("/api/scenarios/first-deploy/note").json()["text"]


def test_compare_and_errors():
    d = client.get("/api/scenarios/clean").json()
    body = {"staging": d["staging"], "restricted": d["restricted"]}
    assert client.post("/api/compare", json=body).json()["verdict"] == "READY"
    assert client.post("/api/compare", json={"staging": {}, "restricted": {}}).status_code == 422
    assert client.get("/api/scenarios/nope").status_code == 404
