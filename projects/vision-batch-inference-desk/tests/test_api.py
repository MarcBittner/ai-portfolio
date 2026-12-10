from fastapi.testclient import TestClient

from vision_batch.api import app

client = TestClient(app)


def test_page_health_and_frame():
    assert client.get("/health").json()["status"] == "ok"
    assert "Run the batch" in client.get("/").text
    assert client.get("/api/frame/3.bmp").content[:2] == b"BM"
    assert client.get("/api/frame/9999.bmp").status_code == 404


def test_run_then_ask_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.post("/api/run", json={"job": "t"}).json()["report"]["processed"] == 477
    d = client.post("/api/ask", json={"job": "t", "question": "pedestrians at night"}).json()
    assert d["source"].startswith("offline rules")
    assert d["result"]["matched"] > 0
    assert all(doc["condition"] == "night" for doc in d["result"]["docs"])


def test_unknown_model_is_a_404():
    assert client.post("/api/run", json={"model": "nope"}).status_code == 404
