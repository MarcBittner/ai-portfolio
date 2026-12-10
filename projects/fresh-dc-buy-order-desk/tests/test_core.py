import pytest

from buydesk import evals, forecast, llm, notes
from buydesk.desk import Desk, Refused


def test_eval_gate_passes():
    assert evals.run()["gate"] == "PASS", evals.run()["cases"]


@pytest.mark.parametrize("guard", evals.GUARDS)
def test_each_safeguard_is_load_bearing(guard):
    assert evals.run(frozenset({guard}))["gate"] == "FAIL"


def test_recent_rate_beats_the_slow_forecast_when_demand_moves():
    for sku in ("STRAW", "ROMA"):
        line = forecast.propose(sku)
        system = forecast.outcome(sku, line["proposed"])
        recent = forecast.outcome(sku, line["at_recent_rate"])
        assert sum(recent.values()) < sum(system.values()), (sku, system, recent)


def test_held_line_needs_a_count():
    d = Desk()
    with pytest.raises(Refused, match="hold"):
        d.decide("SPIN", 10)
    line = d.confirm_count("SPIN", 85)
    assert line["status"] != "hold"
    d.decide("SPIN", line["proposed"])


def test_override_needs_a_reason_and_waste_needs_a_second_yes():
    d = Desk()
    with pytest.raises(Refused) as e:
        d.decide("BANA", 1)
    assert e.value.code == "reason"
    with pytest.raises(Refused) as e:
        d.decide("RASP", 500, "other")
    assert e.value.code == "waste"
    d.decide("RASP", 500, "other", accept_waste=True)
    assert "waste risk accepted" in d.log[-1]["text"]


def test_late_truck_raises_the_order():
    d = Desk()
    before = d.line("AVOC")["proposed"]
    after = d.apply("AVOC", "delay_days", 2, "The avocado truck is running 2 days late")
    assert after["proposed"] > before


def test_apply_rejects_a_change_the_note_does_not_support():
    with pytest.raises(Refused):
        Desk().apply("BANA", "demand_pct", 90, "bananas look strong")


def test_model_answer_with_an_invented_number_falls_back_to_rules(monkeypatch):
    reply = llm.Reply('{"sku":"STRAW","kind":"demand_pct","value":90}', "free", "m", "")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: reply)
    got = notes.read("strawberry demand up 30%", use_model=True)
    assert got["value"] == 30 and "refused" in got["model_note"]


def test_unquoted_product_code_from_a_small_model_is_read():
    assert notes.parse('{"sku": AVOC, "kind": "delay_days", "value": 2}')["sku"] == "AVOC"
