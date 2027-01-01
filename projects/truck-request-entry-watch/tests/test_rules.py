import pytest

from truckentry.rules import Rule, figures, judge, more_needed, typed_value, upper_bound


def find(world, slip, layout=None):
    return next(r for r in world["past"] if r["slip"] == slip and (layout is None or r["layout"] != "letter"))


def reasons(world, readings, item, **rule):
    return judge(item, readings[item["id"]], Rule(**rule), world)


def test_missing_field_and_failed_sum_always_go_to_a_person(world, readings):
    for slip, field in (("no_value", "value"), ("no_start", "start_date"), ("vin_typo", "vin")):
        got = reasons(world, readings, find(world, slip), value_limit=10**7, confirm=(), check_per_100=0)
        assert field in [r["field"] for r in got], slip


def test_b_for_k_passes_the_sum_and_the_vehicle_list_finds_it(world, readings):
    item = find(world, "vin_twin", "form")
    assert reasons(world, readings, item, value_limit=10**7, confirm=()) == []
    got = reasons(world, readings, item, value_limit=10**7, confirm=("vin",))
    assert got[0]["field"] == "vin" and item["right"]["vin"] in [o["value"] for o in got[0]["options"]]


def test_value_above_the_clients_limit_goes_to_a_person(world, readings):
    item = max((r for r in world["past"] if not r["slip"]), key=lambda r: r["right"]["value"])
    assert "value" in [r["field"] for r in reasons(world, readings, item, value_limit=100_000)]
    assert reasons(world, readings, item, value_limit=10**7) == []


def test_the_rule_moves_the_four_figures(world, readings):
    loose = figures(world, readings, Rule(value_limit=10**7, confirm=(), check_per_100=0))
    tight = figures(world, readings, Rule(value_limit=100_000, confirm=("vin", "year_make", "policy"),
                                          check_per_100=20))
    assert loose["cases"] == 120 == loose["alone"] + loose["person"]
    assert tight["person"] > loose["person"] and tight["wrong"] < loose["wrong"] and tight["hours"] > loose["hours"]
    assert loose["wrong"] > 0


def test_a_persons_decision_is_a_further_case(world, readings):
    item = find(world, "no_value")
    rule = Rule()
    got = figures(world, readings, rule, [{"id": item["id"], "field": "value", "value": str(item["right"]["value"])}])
    assert got["cases"] == 121


@pytest.mark.parametrize("wrong,seen,expected", [(0, 60, 4.87), (0, 149, 1.99), (1, 60, 7.66)])
def test_how_many_of_100_could_still_be_wrong(wrong, seen, expected):
    assert 100 * upper_bound(wrong, seen) == pytest.approx(expected, abs=0.01)


def test_how_many_more_must_be_seen():
    assert more_needed(0, 60, 0.02) == 149 - 60
    assert upper_bound(1, 60 + more_needed(1, 60, 0.02)) <= 0.02 < upper_bound(1, 59 + more_needed(1, 60, 0.02))
    assert upper_bound(0, 0) == 1


def test_the_policy_checkbox_moves_the_figures_under_the_first_rule(world, readings):
    on = figures(world, readings, Rule())
    off = figures(world, readings, Rule(confirm=()))
    assert off["wrong"] > on["wrong"] and off["alone"] > on["alone"]


def test_no_offered_answer_is_one_the_page_would_refuse(world, readings):
    rule = Rule(value_limit=100_000, confirm=("vin", "year_make", "policy"))
    for item in world["past"]:
        for reason in judge(item, readings[item["id"]], rule, world):
            for option in reason["options"]:
                typed_value(reason["field"], str(option["value"]))
