from fastapi.testclient import TestClient

from agrd.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "Agent governance" in c.get("/").text


def test_plan_signal_and_reset():
    c.post("/api/signal/reset")
    base = c.post("/api/plan", json={}).json()
    rank = {r["id"]: r["rank"] for r in base["ranked"]}
    c.post("/api/signal", json={"ask_id": "A4", "partners": 3})
    after = c.post("/api/plan", json={}).json()
    assert {r["id"]: r["rank"] for r in after["ranked"]}["A4"] < rank["A4"]
    c.post("/api/signal/reset")
    assert c.post("/api/plan", json={}).json()["signals"] == {}


def test_all_zero_weights_is_422():
    r = c.post("/api/plan", json={"demand": 0, "revenue": 0, "impact": 0, "ease": 0})
    assert r.status_code == 422


def test_unknown_ids_404():
    assert c.post("/api/signal", json={"ask_id": "Z9"}).status_code == 404
    assert c.post("/api/translate", json={"policy": "P1", "integration": "nope"}).status_code == 404


def test_check_writes_audit():
    c.post("/api/signal/reset")
    c.post("/api/check", json={"agent": "code-review-bot", "tool": "run_shell", "scope": "repo/src"})
    log = c.get("/api/audit").json()["log"]
    assert log[-1]["decision"] == "deny" and log[-1]["policy"] == "P1"
