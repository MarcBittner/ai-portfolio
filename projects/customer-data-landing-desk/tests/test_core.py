import pytest
from fastapi.testclient import TestClient

from landing import data, engine
from landing.api import app

client = TestClient(app)
GOOD = data.SUGGESTED_MAPPING
FIXED = {f["id"]: f["suggested"] for f in data.FIXES}


def failed(mapping=GOOD, fixes=FIXED):
    return {(c["asset"], c["name"]) for c in engine.run(mapping, fixes)["checks"] if not c["passed"]}


def test_only_the_two_way_columns_wait_for_a_person():
    assert {p["key"] for p in engine.proposals() if p["review"]} == set(GOOD)


def test_suggested_answers_reach_a_report():
    result = client.post("/api/run", json={"mapping": GOOD, "fixes": FIXED}).json()
    assert result["ready"] and result["sent"] == "sent"
    assert {a["state"] for a in result["assets"]} == {"built"}
    assert len(result["paid_twice"]) == 3


def test_report_total_is_the_spend_counted_once():
    result = engine.run(GOOD, FIXED)
    rate = data.RATES
    travel = data.FEEDS["travel"][:12] + data.FEEDS["travel"][13:]
    tickets = {r["PNR / Ticket"] for r in travel}
    claims = {p["claim"] for p in result["paid_twice"]}
    want = sum(float(r["Fare Total"]) * rate[r["Curr"]] for r in travel)
    want += sum(float(r["Billing Amt"]) * rate[r["Ccy"]] for r in data.FEEDS["card"] if r["Ticket Ref"] not in tickets)
    want += sum(float(r["Claimed Amount"]) * rate["EUR" if r["Currency"] == "EURO" else r["Currency"]]
                for r in data.FEEDS["expense"] if r["Claim No"] not in claims)
    assert sum(r["usd"] for r in result["report"]) == pytest.approx(want, abs=0.5)


def test_nothing_answered_builds_no_report():
    result = engine.run()
    assert not result["ready"] and result["report"] is None and result["sent"] == "held"


@pytest.mark.parametrize(("right", "wrong", "target", "asset"), [
    ("travel.Fare Total", "travel.Base Fare", "amount", "stg_travel"),
    ("card.Trans Date", "card.Post Date", "spend_date", "stg_card"),
    ("hr.Cost Ctr", "hr.Legacy CC", "cost_centre", "dim_org"),
    ("expense.Claimed Amount", "expense.Reimbursed Amount", "amount", "stg_expense"),
])
def test_each_wrong_column_is_caught(right, wrong, target, asset):
    assert asset in {a for a, _ in failed({**GOOD, right: "ignore", wrong: target})}


@pytest.mark.parametrize(("fix", "asset"), [("duplicate", "stg_travel"), ("currency", "stg_expense"),
                                            ("orphan", "dim_org")])
def test_each_problem_left_alone_blocks(fix, asset):
    assert asset in {a for a, _ in failed(fixes={**FIXED, fix: "keep"})}


def test_a_failure_blocks_what_depends_on_it():
    states = {a["name"]: a["state"] for a in engine.run(GOOD, {**FIXED, "orphan": "keep"})["assets"]}
    assert (states["dim_org"], states["fct_spend"], states["weekly_report"]) == ("failed", "blocked", "blocked")


@pytest.mark.parametrize("delivery", ["short", "late", "renamed"])
def test_a_bad_delivery_holds_the_report(delivery):
    result = engine.run(GOOD, FIXED, delivery)
    assert result["sent"] == "held" and len(result["alerts"]) == 1


def test_wrong_input_names_the_field():
    for body, field in [({"mapping": {"hr.Nope": "ignore"}}, "mapping.hr.Nope"),
                        ({"mapping": {"hr.Cost Ctr": "amount"}}, "mapping.hr.Cost Ctr"),
                        ({"fixes": {"orphan": "x"}}, "fixes.orphan"), ({"delivery": "x"}, "delivery")]:
        response = client.post("/api/run", json=body)
        assert response.status_code == 422 and field in response.json()["detail"]


def test_handover_only_when_ready():
    assert client.post("/api/handover", json={}).status_code == 422
    text = client.post("/api/handover", json={"mapping": GOOD, "fixes": FIXED}).text
    for part in ("Data delivery", "Hierarchy mapping", "Scheduled reporting", "Pipeline monitoring"):
        assert part in text
    assert "Castings > Plant engineering" in text
