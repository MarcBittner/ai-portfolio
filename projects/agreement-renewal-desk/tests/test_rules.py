from datetime import date

from renewaldesk import rules


def suite(bought=100, used=50, value=1000, ends=date(2027, 3, 1), name="Security"):
    return {"name": name, "bought": bought, "used": used, "value": value, "ends": ends}


def test_adoption_is_weighted_by_value():
    assert rules.adoption([suite(used=100, value=3000), suite(used=0, value=1000)]) == 0.75


def test_low_adoption_near_renewal_is_a_rescue():
    assert rules.play([suite(used=40)])["name"] == "Rescue renewal"


def test_three_end_dates_suggest_one_agreement():
    suites = [suite(used=90, ends=date(2027, m, 1)) for m in (8, 9, 10)]
    assert rules.play(suites)["name"] == "Move to one agreement"


def test_agreement_applies_growth_then_term_discount():
    result = rules.agreement([suite(value=100_000)], term=5, growth=10)
    assert (result["annual"], result["total"]) == (96_800, 484_000)


def test_forecast_weights_by_stage():
    result = rules.forecast({"a": "Commit", "b": "Qualify"}, {"a": 100, "b": 100}, 300)
    assert (result["weighted"], result["committed"], result["gap"]) == (110, 100, 190)
