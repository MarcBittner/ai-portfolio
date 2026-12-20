from fastapi.testclient import TestClient

from roadmap.api import app
from roadmap.bad import BAD_PLANS

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200


def test_plan_then_check_round_trip():
    p = client.post("/api/plan", json={"scenario": "steady-quarter"}).json()
    r = client.post("/api/check", json={"scenario": "steady-quarter", "picks": p["order"]}).json()
    assert r["accepted"] is True


def test_unknown_scenario():
    assert client.post("/api/plan", json={"scenario": "x"}).status_code == 404


def test_bad_plans_via_api():
    for b in BAD_PLANS:
        r = client.post("/api/check", json={"scenario": b["scenario"], "picks": b["picks"]}).json()
        assert r["accepted"] is False and r["reason"]
