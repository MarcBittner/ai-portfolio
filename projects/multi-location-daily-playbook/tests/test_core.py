from datetime import date

from playbook import brief, desk, forecast, invoices, plan
from playbook.data import TOMORROW
from playbook.evaluate import evaluate


def test_forecast_beats_last_week():
    bt = forecast.backtest()
    assert bt["model_mape"] < bt["naive_mape"]


def test_event_uplift_applied():
    f = forecast.predict("ballpark", TOMORROW)
    assert f["events"] and f["covers"] > f["base"] * 1.2


def test_forecast_uses_only_past_days():
    a = forecast.predict("harbor", date(2026, 12, 2), upto=date(2026, 12, 1))
    assert a["weeks_used"] == 4


def test_staffing_bands():
    assert plan.staffing("campus", 468)["action"] == "cut"
    assert plan.staffing("harbor", 315)["action"] == "add"
    assert plan.staffing("oakridge", 290)["action"] == "hold"


def test_orders_round_up_to_cases():
    o = {x["item"]: x for x in plan.orders("ballpark", 516)}
    assert o["chicken"]["qty"] % 40 == 0 and o["chicken"]["cases"] >= 1


def test_second_pass_drops_lookalikes():
    assert len(invoices.run(False)) == 6 and len(invoices.run(True)) == 4
    dropped = {(c["inv"], c["line"]) for c in invoices.run(False) if c["verdict"] == "dropped"}
    assert dropped == {("INV-7716", 2), ("INV-7718", 1)}


def test_overcharge_amounts():
    by = {(c["inv"], c["line"]): c["cents"] for c in invoices.run()}
    assert by[("INV-7714", 1)] == 3000 and by[("INV-7718", 2)] == 2100
    assert by[("INV-7716", 1)] == 7400 and by[("INV-7719", 2)] == 10080


def test_brief_checker_rejects_invented_number_and_other_location():
    fx = brief.facts("campus")
    t = brief.template(fx)
    assert brief.check(t, fx) is None
    assert brief.check(t.replace("468", "999"), fx)
    assert brief.check(t + " Harbor Hotel Bistro is busy.", fx)


def test_close_day_prices_accepted_only():
    d = desk.Desk()
    d.decide("staff-campus", "accept")
    d.decide("staff-harbor", "decline")
    r = d.close_day()
    got = {x["id"]: x for x in r["rows"]}
    assert got["staff-campus"]["cents"] == 18400
    assert got["staff-harbor"]["cents"] == 0 and r["total_cents"] == 18400


def test_cut_too_deep_is_priced_as_a_loss():
    d = desk.Desk()
    d.decide("staff-galleria", "accept")
    row = next(x for x in d.close_day()["rows"] if x["id"] == "staff-galleria")
    assert "short" in row["note"]


def test_audit_chain_detects_tampering():
    d = desk.Desk()
    d.decide("staff-campus", "accept")
    assert d.verify_chain()
    d.audit[0]["detail"] = "x"
    assert not d.verify_chain()


def test_eval_gate_passes():
    assert evaluate()["pass"]
