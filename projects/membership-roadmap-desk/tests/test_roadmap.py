from fastapi.testclient import TestClient

from roadmap import core
from roadmap.api import app

client = TestClient(app)


def post(**body):
    return client.post("/api/plan", json=body)


def rows(order, **kw):
    return {r["id"]: r for r in post(order=order, **kw).json()["rows"]}


def test_order_decides_what_slips():
    assert rows(["billing", "checkout", "data"], reserve=40)["data"]["done"] is None
    assert rows(["data", "billing", "checkout"], reserve=40)["data"]["done"]


def test_work_never_exceeds_capacity():
    for q in post(order=core.DEFAULT_ORDER, reserve=40).json()["load"]:
        assert all(t["used"] <= t["capacity"] for t in q["teams"])


def test_needed_work_must_come_first():
    assert "move One clean member" in rows(["aichat", "data"])["aichat"]["note"]
    assert "not funded" in rows(["aichat"])["aichat"]["note"]
    r = rows(["data", "aichat"])
    assert r["aichat"]["quarters"][0] > r["data"]["done"]


def test_checkout_before_gates_is_a_risk():
    assert any("before release gates" in x for x in post(order=["checkout"]).json()["risks"])
    assert not any("before release gates" in x for x in post(order=["gates", "site", "data", "checkout"]).json()["risks"] if "Checkout" in x)


def test_vendor_claim_counts_a_quarter():
    waiting = {w["name"]: w["per_month"] for w in post(order=[]).json()["waiting"]}
    assert waiting["AI answers for member support"] == 4500


def test_note_names_what_waits_and_its_cost():
    note = post(order=["gates"]).json()["note"]
    assert "Release gates and one-click rollback, live end of Q1" in note
    assert "Replace the homegrown renewal job: $11,200" in note


def test_bought_weeks_that_move_nothing_are_called_out():
    safe = ["gates", "site", "billing", "search", "checkout", "aitests", "data", "aichat"]
    assert any("nothing goes live sooner" in x for x in post(order=safe, extra_partner=40).json()["risks"])
    assert not any("nothing goes live sooner" in x for x in post(order=core.DEFAULT_ORDER, extra_partner=40).json()["risks"])


def test_bad_input_names_the_field():
    for body, field in (({"order": ["nope"]}, "order"), ({"order": [], "reserve": 90}, "reserve")):
        r = post(**body)
        assert r.status_code == 422 and field in r.json()["detail"][0]["loc"]


def test_page_is_served():
    assert "Roadmap tradeoff desk" in client.get("/").text
