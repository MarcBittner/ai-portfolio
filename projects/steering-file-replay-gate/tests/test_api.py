from fastapi.testclient import TestClient

from steering_gate.api import app

c = TestClient(app)


def test_pages_and_gate(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert c.get("/health").json()["status"] == "ok"
    assert "Steering file replay gate" in c.get("/").text
    cfg = c.get("/api/config").json()
    assert c.post("/api/gate", json={"file": cfg["base"]}).json()["verdict"] == "merge"
    assert c.post("/api/gate", json={"file": ""}).json()["verdict"] == "blocked"
    assert c.post("/api/live", json={"file": cfg["base"], "task_id": "T1"}).json()["ok"] is False
    assert c.post("/api/live", json={"file": "", "task_id": "nope"}).status_code == 404
    assert c.get("/api/eval").json()["cases"] > 20
