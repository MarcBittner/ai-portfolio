from datetime import date

from fastapi.testclient import TestClient

from request_desk.api import app
from request_desk.scoring import plan, route, score

BASE = dict(kind="feature", revenue_at_risk_month=0, savings_month=0, customers_affected=0,
            effort_days=5, compliance=False, outage_risk=False, repeatable=False, human_judgment="low")
client = TestClient(app)


def test_cheaper_work_with_same_value_ranks_higher():
    a = score({**BASE, "savings_month": 5000, "effort_days": 4})["score"]
    b = score({**BASE, "savings_month": 5000, "effort_days": 40})["score"]
    assert a > b


def test_routes():
    assert route({**BASE, "kind": "question"})["route"] == "answer"
    assert route({**BASE, "compliance": True, "repeatable": True})["route"] == "build"
    assert route({**BASE, "repeatable": True, "effort_days": 30})["route"] == "buy"
    assert route({**BASE, "repeatable": True})["route"] == "automate"
    assert route({**BASE, "human_judgment": "high"})["route"] == "human"
    assert route(BASE)["route"] == "build"


def test_plan_holds_reserve_and_defers():
    items = [{"id": i, "score": 10 - i, "effort_days": 10, "route": "build"} for i in range(5)]
    p = plan(items, 40, date(2026, 1, 5))
    assert p["reserve_days"] == 10
    assert [s["id"] for s in p["scheduled"]] == [0, 1, 2]
    assert [d["id"] for d in p["deferred"]] == [3, 4]
    assert p["scheduled"][0]["start"] == "2026-01-05"


def test_api_flow():
    client.post("/api/reset")
    rows = client.get("/api/requests").json()
    assert len(rows) == 12
    assert rows[0]["score"] >= rows[-1]["score"]
    r = client.post("/api/requests", json={"title": "Fix gift card typo", "area": "storefront"})
    assert r.status_code == 201 and r.json()["id"] == 13
    assert client.get("/api/requests/999").status_code == 404
    assert client.post("/api/requests", json={"title": "x", "area": "nope"}).status_code == 422
    small = client.get("/api/plan", params={"capacity_days": 20}).json()
    big = client.get("/api/plan", params={"capacity_days": 200}).json()
    assert len(small["scheduled"]) < len(big["scheduled"])
    assert client.get("/api/plan", params={"capacity_days": 1}).status_code == 400
    assert client.get("/health").status_code == 200
