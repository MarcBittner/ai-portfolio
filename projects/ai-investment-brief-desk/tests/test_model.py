from fastapi.testclient import TestClient

from invest import data, model
from invest.api import app

FLAT = {"name": "x", "track": "efficiency", "volume": 100, "unit": 50, "share": 50, "build": 30_000, "run": 6_000,
        "months": 3, "feasibility": 3, "risk": 3, "data": 3, "users": "a team"}


def test_business_case_by_hand():
    # 2,500 a month at full use; months 4-9 ramp 1/6..6/6 (3.5 full months), months 10-36 full (27)
    c = model.case(FLAT, {**model.DEFAULTS, "adoption": 100, "discount": 0})
    assert c["benefit"] == 2500 * 30.5
    assert c["tco"] == 30_000 + 500 * 33
    assert c["npv"] == c["benefit"] - c["tco"]
    assert c["payback"] == 22


def test_unready_data_is_never_funded():
    out = model.assess(data.IDEAS, {})
    funded = [r for r in out["rows"] if r["verdict"] == "invest"]
    assert len(funded) == 2
    assert all(r["data"] >= model.MIN_DATA and r["case"]["npv"] > 0 for r in funded)
    held = {r["name"] for r in out["rows"] if r["verdict"] == "fix data first"}
    assert held == {"Parts demand forecast", "Predictive maintenance plan product"}


def test_break_even_is_the_first_adoption_that_pays():
    a = model.DEFAULTS
    idea = data.IDEAS[0]
    even = model.break_even_adoption(idea, a)
    assert model.npv(model.cash_flow(idea, even), a["discount"]) >= 0 > model.npv(model.cash_flow(idea, even - 1), a["discount"])


def test_api_recomputes_brief_from_the_visitor_numbers():
    client = TestClient(app)
    start = client.get("/api/start").json()
    low = client.post("/api/assess", json={"ideas": start["ideas"], "assumptions": {"adoption": 0}}).json()
    assert "fund no build yet" in low["brief"]
    usual = client.post("/api/assess", json={"ideas": start["ideas"]}).json()
    assert "fund 2 of 7 ideas" in usual["brief"]
    assert client.post("/api/assess", json={"ideas": [{**FLAT, "build": 0}]}).status_code == 422
