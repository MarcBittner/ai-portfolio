from fastapi.testclient import TestClient

from releasedesk.api import app


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/api/plan").json()["decision"] == "HOLD"
    android = next(c for c in client.get("/api/signals").json()["clusters"] if c["component"] == "android-app")
    assert client.post(f"/api/signals/{android['id']}/approve").status_code == 409
    assert client.post(f"/api/signals/{android['id']}/draft").json()["by"] == "template"
    assert client.post(f"/api/signals/{android['id']}/approve").status_code == 200
    plan = client.get("/api/plan").json()
    assert plan["decision"] == "GO", plan["criteria"]
    assert any(t["why"] == "escaped defect" for t in plan["selected"])
    assert client.get("/api/metrics").json()["approved"] == 1
    client.post("/api/reset")
    assert client.get("/api/plan").json()["decision"] == "HOLD"
