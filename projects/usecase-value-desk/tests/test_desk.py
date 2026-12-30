from fastapi.testclient import TestClient

from usecase_desk import engine
from usecase_desk.api import app

client = TestClient(app)


def sign(case="late", leaky=False, **changes):
    brief = engine.example_brief(case) | changes
    return client.post("/api/brief", json={"case": case, "share": 0.1, "leaky": leaky,
                                           "brief": brief}).json()


def test_complete_brief_is_signed_with_the_backtest_value():
    signed = sign()
    assert signed["signed"] and signed["problems"] == []
    assert signed["promise_year"] == engine.backtest("late", 0.1)["lift_year"] > 0
    assert f"${signed['promise_year']:,}" in signed["page"]


def test_brief_is_refused_without_number_owner_or_window():
    for field, value in (("kpi", "Fewer late shipments"), ("owner", "Operations team"),
                         ("target", "Shipment is late"), ("sources", " ")):
        result = sign(**{field: value})
        assert not result["signed"] and result["page"] is None and len(result["problems"]) == 1


def test_after_the_fact_column_inflates_value_and_blocks_signing():
    assert (engine.backtest("late", 0.1, True)["lift_year"]
            > 1.5 * engine.backtest("late", 0.1)["lift_year"])
    assert not sign(leaky=True)["signed"]


def test_ranking_puts_unready_data_down_despite_money():
    ranked = engine.rank()
    by_id = {r["id"]: r for r in ranked}
    assert ranked[-1]["id"] == "breakdown" and not by_id["breakdown"]["can_start"]
    assert [r["score"] for r in ranked] == sorted((r["score"] for r in ranked), reverse=True)


def test_no_recorded_outcomes_means_no_backtest_and_no_verdict():
    assert client.post("/api/backtest", json={"case": "breakdown"}).status_code == 409
    after = {"case": "breakdown", "used": 1, "held": 1}
    assert client.post("/api/after", json=after).status_code == 409
    assert not sign("breakdown")["signed"]


def test_delivery_verdicts():
    assert engine.after_launch("late", 0.1, 1.0, 1.0)["verdict"] == "Delivered"
    assert engine.after_launch("late", 0.1, 0.4, 0.9)["verdict"] == "Adoption problem"
    assert engine.after_launch("late", 0.1, 1.0, 0.1)["verdict"] == "Model problem"
    full = engine.after_launch("late", 0.1, 1.0, 1.0)
    assert full["delivered_year"] == full["promise_year"]


def test_bad_input_is_refused():
    assert client.post("/api/backtest", json={"case": "nope"}).status_code == 422
    assert client.post("/api/backtest", json={"case": "late", "share": 2}).status_code == 422
    assert client.get("/").status_code == 200
