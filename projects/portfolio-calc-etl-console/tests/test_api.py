from fastapi.testclient import TestClient

from etlcalc.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json() == {"status": "ok"}
    assert "Portfolio calculation ETL console" in c.get("/").text


def test_run_clean_and_override():
    base = c.post("/api/run", json={"scenario": "clean"}).json()
    capped = c.post("/api/run", json={"scenario": "clean", "max_weight": 0.025}).json()
    assert base["status"] == "ok" and capped["status"] == "ok"
    assert capped["summary"]["max_target_weight"] <= 0.025 + 1e-9
    assert capped["summary"]["max_target_weight"] < base["summary"]["max_target_weight"]


def test_halted_run_returns_rejects():
    d = c.post("/api/run", json={"scenario": "bad_feed"}).json()
    assert d["status"] == "halted" and d["rejects"]


def test_impossible_cap_is_422_and_unknown_scenario_404():
    assert c.post("/api/run", json={"scenario": "clean", "max_weight": 0.01}).status_code == 422
    assert c.post("/api/run", json={"scenario": "nope"}).status_code == 404


def test_config_endpoint_returns_text():
    assert "reject_rate_halt" in c.get("/api/config").json()["text"]
