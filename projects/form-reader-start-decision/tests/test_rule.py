import pytest

from formstart import rule
from formstart.count import count
from formstart.data import BUILD_SEEDS, COUNT_SEEDS, MAIN_SEED, MAIN_WORLD, Effect, World, make_cases


def test_the_overall_average_hides_the_harmed_group():
    today, pilot = make_cases(MAIN_SEED, MAIN_WORLD)

    def average(cases):
        days = [c.shipped for c in cases if c.shipped is not None]
        return sum(days) / len(days)

    assert average(pilot) < average(today)  # the weekly report looks good


def test_the_rule_does_not_start_the_held_group():
    today, pilot = make_cases(MAIN_SEED, MAIN_WORLD)
    answers = rule.decide(today, pilot)
    assert answers["free"] == "hold"
    assert [answers[g] for g in ("covered", "approval", "copay")] == ["start"] * 3


def test_open_and_cancelled_cases_are_not_left_out():
    today, _ = make_cases(MAIN_SEED, MAIN_WORLD)
    cases = [c for c in today if c.group == "free"]
    base = rule.figures(cases, ai=False)
    shipped_only = rule.figures([c for c in cases if c.shipped is not None], ai=False)
    assert base["shipped_by_day"] < shipped_only["shipped_by_day"]
    for c in cases:
        if c.shipped is None:
            c.cancelled, c.watched = 3.0, 3
    assert rule.figures(cases, ai=False)["shipped_by_day"] < shipped_only["shipped_by_day"]


def test_too_few_is_never_a_start():
    today, pilot = make_cases(MAIN_SEED, MAIN_WORLD)
    assert rule.decide(today, pilot[:60]) == {g: "tell" for g in ("covered", "approval", "copay", "free")}


def test_the_income_check_moves_the_group_to_too_few_not_to_start():
    today, pilot = make_cases(MAIN_SEED, MAIN_WORLD)
    assert rule.decide(today, pilot, "income")["free"] == "tell"
    assert rule.decide(today, pilot, "training") == rule.decide(today, pilot)


def test_count_keeps_its_own_seeds_and_beats_the_overall_average():
    assert not set(COUNT_SEEDS) & set(BUILD_SEEDS)
    out = count(COUNT_SEEDS)
    assert out["pilots"] == 200
    assert out["harmed"] + out["unharmed"] == 800
    assert out["harmed_started"] < out["average_harmed_started"]


@pytest.mark.parametrize("effect", [Effect(missed=0.7), Effect(extra_errors=0.07)])
def test_the_smallest_harm_of_the_count_is_past_the_limit(effect):
    # The count calls these groups harmed, so on very many cases the truth must show it.
    world = World(effects=(effect,) * 4, missing=(0.35,) * 4, today_cases=60000, pilot_cases=60000)
    today, pilot = make_cases(1, world)
    assert set(rule.decide(today, pilot).values()) == {"hold"}
