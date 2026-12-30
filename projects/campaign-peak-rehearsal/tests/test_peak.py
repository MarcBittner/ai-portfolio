from fastapi.testclient import TestClient

from peak import core
from peak.api import app

client = TestClient(app)


def test_the_default_send_is_not_ready_and_the_erp_gives_first():
    r = core.simulate({})
    assert not r["holds"] and r["first_to_break"] == "ERP posting"
    assert 0 < r["orders_lost"] < r["orders_offered"]


def test_a_queue_keeps_orders_and_leaves_a_backlog():
    before, after = core.simulate({}), core.simulate({}, ["erp_queue"])
    erp = next(p for p in after["parts"] if p["id"] == "erp")
    assert after["orders_lost"] < before["orders_lost"]
    assert erp["backlog"] > 0 and erp["drain_minutes"] == 0


def test_the_cheapest_plan_holds_fits_the_weeks_and_needs_each_item():
    inputs = {"weeks": 20}
    plan = core.cheapest(inputs)
    assert plan["holds"] and plan["fixes"] and plan["weeks"] <= 20
    assert core.simulate(inputs, plan["fixes"])["holds"]
    for f in plan["fixes"]:
        assert not core.simulate(inputs, [x for x in plan["fixes"] if x != f])["holds"]


def test_no_time_means_no_plan():
    plan = core.cheapest({"weeks": 0})
    assert not plan["holds"] and plan["fixes"] == []


def test_api_rejects_unknown_and_out_of_range_input():
    assert client.post("/api/run", json={"fixes": ["nope"]}).status_code == 422
    assert client.post("/api/run", json={"capacity": {"erp": 0}}).status_code == 422
    assert client.post("/api/run", json={"surge": 1000}).status_code == 422
    assert client.post("/api/run", json={}).json()["note"].startswith("Campaign readiness")
