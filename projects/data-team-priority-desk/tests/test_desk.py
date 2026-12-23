from fastapi.testclient import TestClient

from priodesk import brief, plan, requests, warehouse
from priodesk.api import app

client = TestClient(app)


def test_nobody_is_given_more_than_their_days():
    p = plan.plan(requests.seed(), [])
    assert all(m["used"] <= m["days"] for m in p["team"])
    assert {i["status"] for i in p["items"]} == {"this sprint", "not now"}
    assert all(i["why_not"] and i["reply"] for i in p["items"] if i["status"] == "not now")


def test_pulling_a_request_in_pushes_others_out():
    before = {i["id"] for i in plan.plan(requests.seed(), [])["items"] if i["status"] == "this sprint"}
    waiting = next(i["id"] for i in plan.plan(requests.seed(), [])["items"] if i["id"] == "R-07")
    after = {i["id"] for i in plan.plan(requests.seed(), [waiting])["items"] if i["status"] == "this sprint"}
    assert waiting not in before and waiting in after
    assert before - after


def test_senior_work_goes_to_the_senior_engineer():
    for i in plan.plan(requests.seed(), [])["items"]:
        if i["skill"] == "senior engineer" and i["owner"]:
            assert i["owner"] == "Jordan"


def test_too_big_request_says_to_split():
    r = client.post("/api/plan", json={}).json()
    assert "Split it first" in next(i for i in r["items"] if i["id"] == "R-13")["why_not"]


def test_request_with_no_decision_waits_until_pulled_in():
    def item(pins):
        return next(i for i in plan.plan(requests.seed(), pins)["items"] if i["id"] == "R-10")

    assert "No decision named" in item([])["why_not"]
    assert item(["R-10"])["status"] == "this sprint"


def test_added_request_is_ranked():
    new = {"team": "Product", "title": "New question", "decision": "Something", "due_days": 7,
           "value_usd": 900000, "effort_days": 2, "skill": "analyst", "shape": "text", "learner_level": True}
    item = next(i for i in client.post("/api/plan", json={"added": [new]}).json()["items"] if i["id"] == "N-01")
    assert item["status"] == "this sprint" and item["fix"]["guardrail"]


def test_risk_list_follows_the_rule():
    rows = warehouse.risks()
    act = [r for r in rows if r["risk"] == "act now"]
    assert len(act) >= 4
    assert all(r["days_to_renewal"] <= 90 and r["usage_drop_pct"] >= 25 for r in act)


def test_two_old_counts_differ_from_the_agreed_one():
    d = warehouse.definitions()
    assert d["success"] < d["agreed"] < d["sales"] <= d["seats"]
    assert warehouse.checks()["passed"] == warehouse.checks()["total"] > 10


def test_model_never_sees_account_names_or_learners():
    seen = {}

    def chat(system, prompt, visitor):
        seen["prompt"] = prompt
        return " ".join(line.split(":")[0] + " call them." for line in prompt.splitlines()), "test model"

    out = brief.write(warehouse.risks(), chat=chat)
    assert out["source"] == "test model"
    assert all(r["account_name"] not in seen["prompt"] for r in warehouse.risks())
    assert "-L0" not in seen["prompt"]


def test_bad_draft_falls_back_to_template():
    out = brief.write(warehouse.risks(), chat=lambda *a: ("All is fine.", "test model"))
    assert out["source"].startswith("Fixed template") and "left out" in out["checked"]


def test_pages_and_health():
    assert client.get("/health").json()["status"] == "ok"
    assert "Data team priority desk" in client.get("/").text
    assert client.post("/api/brief").json()["text"]
