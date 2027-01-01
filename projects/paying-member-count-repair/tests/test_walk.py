import random

import pytest

from memberdesk import desk, generate

REPAIRS = ["none", "chart", "warehouse", "source"]


def random_params(rng):
    return generate.Params(
        seed=rng.randrange(10**9), visitors=rng.randrange(40, 400), trial_rate=rng.uniform(0.05, 0.6),
        pay_rate=rng.uniform(0.1, 1.0), refused_share=rng.uniform(0, 0.2), second_try_share=rng.uniform(0, 0.4),
        comeback_share=rng.uniform(0, 0.3), november_visitors=rng.randrange(0, 80), retry_share=rng.uniform(0, 0.2),
        refund_share=rng.uniform(0, 0.2), double_report_share=rng.uniform(0, 0.2))


@pytest.mark.parametrize("case", range(50))
def test_the_steps_add_up_person_by_person(case):
    month = desk.Month(generate.month(random_params(random.Random(case))))
    for repair in REPAIRS:
        view = month.view(repair)
        top, bottom = view["figures"][0]["value"], view["figures"][2]["value"]
        walk = view["walk"]
        assert top + sum(step["change"] for step in walk["steps"]) == bottom
        per_person = {}
        for step in walk["steps"]:
            for user, change in step["by_user"].items():
                per_person.setdefault(user, []).append((step["id"], change))
        for user in set(month.messages) | month.finance:
            mine = per_person.get(user, [])
            assert sum(change for _, change in mine) == int(user in month.finance) - month.count(user, repair)
            assert len([s for s, _ in mine if s != "sent_twice"]) <= 1
    assert "unexplained" not in month.causes.values()


def test_counting_each_person_once_is_not_the_cure():
    month = desk.Month(generate.month())
    chart = month.view("chart")
    assert chart["figures"][0]["value"] > chart["figures"][2]["value"]
    assert "card_refused" in [s["id"] for s in chart["walk"]["steps"]]


def test_with_the_repair_at_the_source_all_three_agree():
    month = desk.Month(generate.month())
    view = month.view("source")
    assert len({f["value"] for f in view["figures"]}) == 1
    assert view["walk"]["steps"] == []


def test_the_warehouse_model_leaves_the_analytics_tool_as_it_was():
    month = desk.Month(generate.month())
    before, after = month.view("none"), month.view("warehouse")
    assert after["figures"][0]["value"] == before["figures"][0]["value"]
    assert after["figures"][1]["value"] == after["figures"][2]["value"] == before["figures"][2]["value"]


def test_the_marketing_figure_is_a_stop_on_the_walk():
    view = desk.Month(generate.month()).view("none")
    steps = view["walk"]["steps"]
    upto = view["figures"][0]["value"] + sum(s["change"] for s in steps if s["id"] in ("sent_twice", "card_refused"))
    assert upto == view["figures"][1]["value"]


def test_each_step_opens_to_made_up_people_with_events_in_order():
    for step in desk.Month(generate.month()).view("none")["walk"]["steps"]:
        assert len(step["people"]) == 3, step["id"]
        for person in step["people"]:
            stamps = [e["at"] for e in person["events"]]
            assert stamps == sorted(stamps)
