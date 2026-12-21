from fastapi.testclient import TestClient

from layered_defense.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json() == {"status": "ok"}
    assert "Layered defense" in c.get("/").text


def test_state_roundtrip():
    r = c.post("/api/state", json={"applied": [{"cap": "sso-mfa", "stack": "payroll-engine"}]}).json()
    pe = next(s for s in r["stacks"] if s["id"] == "payroll-engine")
    assert pe["level"]["identity"] == 2


def test_rollout_and_404():
    r = c.get("/api/rollout/edr").json()
    assert r["ready"] >= 5 and r["parallel_days"] <= r["serial_days"]
    assert c.get("/api/rollout/nope").status_code == 404


def test_brief():
    assert len(c.post("/api/brief", json={"applied": []}).json()["lines"]) >= 5
