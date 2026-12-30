from fastapi.testclient import TestClient

from shapingdesk.api import app

client = TestClient(app)

BRIEF = {"rules": ["email", "phone_name"], "target": 95, "sources": ["crm", "web"],
         "destinations": ["platforms", "dashboard"], "records_m": 60, "freshness": "daily", "sensitivity": "clear",
         "similar": 2, "engineers": 2, "deadline_weeks": 10, "credit_price": 3}


def plan(**change):
    res = client.post("/api/plan", json=BRIEF | change)
    assert res.status_code == 200, res.text
    return res.json()


def proof(rules):
    return client.post("/api/proof", json={"rules": rules, "target": 95}).json()


def test_looser_rules_link_more_people_and_more_wrong_ones():
    tight = proof(["email", "phone_name"])
    loose = proof(["email", "phone_name", "phone", "initial_zip"])
    assert tight["passes"] and tight["wrong_pairs"] < loose["wrong_pairs"]
    assert loose["coverage"] >= tight["coverage"] and loose["precision"] < 95 and not loose["passes"]
    assert loose["examples"]


def test_recommendation_follows_demand_date_and_proof():
    assert plan()["verdict"] == "Ready to propose"
    assert plan()["shape"] == "Repeatable capability"
    assert plan(similar=0)["shape"] == "Custom solution"
    assert plan(similar=8)["shape"] == "Data product"
    assert plan(similar=8, sensitivity="health")["shape"] == "Repeatable capability"
    assert plan(deadline_weeks=2)["verdict"] == "Propose a smaller first phase"
    bad = plan(rules=["initial_zip", "phone"])
    assert bad["verdict"] == "Not ready to propose" and "wrong people" in bad["summary"]


def test_cost_rises_with_refresh_and_volume():
    assert plan(freshness="streaming")["monthly_usd"] > plan()["monthly_usd"]
    assert plan(records_m=2000)["monthly_usd"] > plan()["monthly_usd"]


def test_wrong_input_names_the_field():
    for change, field in (({"sources": []}, "sources"), ({"engineers": 0}, "engineers"), ({"rules": []}, "rules"),
                          ({"records_m": None}, "records_m")):
        res = client.post("/api/plan", json=BRIEF | change)
        assert res.status_code == 422 and field in res.json()["fields"], res.text


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "Take the tour" in client.get("/").text
