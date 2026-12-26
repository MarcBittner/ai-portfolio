from datetime import date

import pytest

from claimworker import reader, rules, sample

TODAY = date(2026, 6, 1)
BELT_CALL = sample.QUEUE[0]


def reading(call=BELT_CALL, asked=("odometer",), **changes):
    return {**reader.by_rules(sample.transcript(call, asked)), **changes}


def decide(r, prior=(), **contract):
    base = sample.contract(r["contract"], TODAY)
    return rules.adjudicate(r, base and {**base, **contract}, list(prior), TODAY)


def line(d, part):
    return next(x for x in d["lines"] if x["part"] == part)


def test_pays_the_covered_repair_line_by_line():
    d = decide(reading())
    assert d["outcome"] == "authorize"
    pump, belt, pads = (line(d, p) for p in ("water_pump", "timing_belt", "brake_pads"))
    # 2.6 h guide at the $150 cap plus $205 list; the shop asked 3.0 h at $165 plus $218.
    assert (pump["asked"], pump["paid"]) == (71300, 39000 + 20500)
    # The belt loses the 1.9 h already paid with the pump.
    assert (belt["asked"], belt["paid"]) == (75600, 28500 + 9600)
    assert (pads["status"], pads["paid"]) == ("denied", 0)
    assert (d["asked"], d["total"]) == (180700, 87600)


def test_belt_is_a_wear_item_when_no_covered_part_brings_it_in():
    r = reading()
    r["lines"] = [x for x in r["lines"] if x["part"] != "water_pump"]
    d = decide(r)
    assert line(d, "timing_belt")["status"] == "denied"
    assert (d["outcome"], d["total"]) == ("deny", 0)


def test_order_of_the_lines_does_not_change_the_total():
    r = reading()
    r["lines"] = r["lines"][::-1]
    assert decide(r)["total"] == 87600


def test_rough_mileage_is_asked_about_not_guessed():
    d = decide(reading(asked=()))
    assert (d["outcome"], d["missing"]) == ("ask", ["odometer"])


@pytest.mark.parametrize("odometer,outcome", [(100_000, "authorize"), (100_001, "deny")])
def test_mileage_limit_edge(odometer, outcome):
    assert decide(reading(odometer=odometer))["outcome"] == outcome


@pytest.mark.parametrize("contract,outcome", [
    ({"end": TODAY}, "authorize"),
    ({"end": date(2026, 5, 31)}, "deny"),
    ({"start": date(2026, 5, 2)}, "authorize"),
    ({"start": date(2026, 5, 3)}, "deny"),
    ({"start_odometer": 98_412 - 999}, "deny"),
    ({"status": "suspended"}, "deny"),
    ({"last_odometer": 98_413}, "refer"),
    ({"vin8": "X0000000"}, "refer"),
])
def test_contract_checks(contract, outcome):
    assert decide(reading(), **contract)["outcome"] == outcome


def test_wrong_vin_wins_over_a_denial():
    assert decide(reading(odometer=100_001), vin8="X0000000")["outcome"] == "refer"


def test_work_done_before_authorization_is_denied():
    assert decide(reading(work_started=True))["outcome"] == "deny"


def test_doubtful_cause_goes_to_a_person_and_is_never_denied_alone():
    assert decide(reading(cause="sludge"))["outcome"] == "refer"


def test_remaining_liability_caps_the_payment():
    d = decide(reading(), vehicle_value=100000, paid_to_date=60000)
    assert (d["outcome"], d["total"]) == ("authorize", 40000)
    assert decide(reading(), vehicle_value=100000, paid_to_date=100000)["outcome"] == "deny"


def test_repair_that_does_not_exceed_the_deductible_is_denied():
    assert decide(reading(), deductible=97600)["outcome"] == "deny"


def test_authority_limit_edge(monkeypatch):
    monkeypatch.setattr(rules, "AUTHORITY", 87600)
    assert decide(reading())["outcome"] == "authorize"
    monkeypatch.setattr(rules, "AUTHORITY", 87599)
    assert decide(reading())["outcome"] == "refer"


def test_repair_order_already_authorized():
    prior = {"number": "A-1", "total": 87600, "parts": ["water_pump", "timing_belt"]}
    d = decide(reading(), prior=[prior])
    assert (d["outcome"], d["existing"]) == ("duplicate", "A-1")
    # Parts the first authorization did not cover are a supplement, which a person decides.
    assert decide(reading(), prior=[{**prior, "parts": ["water_pump"]}])["outcome"] == "refer"


def test_part_named_twice_goes_to_a_person():
    r = reading()
    r["lines"].append(r["lines"][0])
    assert decide(r)["outcome"] == "refer"


def test_sample_queue_shows_each_outcome():
    got = [decide(reading(c, tuple(c["replies"])))["outcome"] for c in sample.QUEUE]
    assert got == ["authorize", "authorize", "deny", "refer", "refer"]


def test_a_labor_rate_over_the_limit_is_explained_on_the_line():
    assert "Labor paid at $150.00 an hour, not $165.00" in line(decide(reading()), "water_pump")["notes"]
    assert not [n for n in line(decide(reading(labor_rate=15000)), "water_pump")["notes"] if "an hour" in n]
