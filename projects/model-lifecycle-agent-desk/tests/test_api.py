from fastapi.testclient import TestClient

from lifecycle_desk.api import app

c = TestClient(app)


def test_health_and_ui():
    assert c.get("/health").json()["status"] == "ok"
    assert c.get("/").status_code == 200


def test_run_and_unknown():
    r = c.post("/api/run", json={"release": "returns-triage-agent-v2"}).json()
    assert r["final"] == "promote" and r["accepted"]
    assert c.post("/api/run", json={"release": "nope"}).status_code == 404


def test_eval_endpoint():
    assert c.get("/api/eval").json()["gate"] is True
