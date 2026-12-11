from fastapi.testclient import TestClient

from adoptdesk.api import app

client = TestClient(app)


def test_pages_and_health():
    assert client.get("/health").json()["status"] == "ok"
    assert "adoption desk" in client.get("/").text
    assert client.get("/metrics").text.startswith("# TYPE")


def test_run_and_bad_input():
    assert client.post("/api/run", json={"change": "k8s-upgrade", "upto": 0}).json()["adopted"] > 0
    assert client.post("/api/run", json={"change": "nope"}).status_code == 422
    assert client.post("/api/run", json={"change": "k8s-upgrade", "tags": {"checkout": "approved"}}).status_code == 422


def test_without_a_gateway_the_answer_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/replies", json={"change": "k8s-upgrade", "texts": ["ship it"], "use_model": True}).json()
    assert r["model"]["used"] is False and r["model"]["error"]
