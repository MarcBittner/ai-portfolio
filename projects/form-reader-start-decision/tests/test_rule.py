from formstart import rule
from formstart.data import MAIN_SEED, make_cases


def test_the_overall_average_hides_the_harmed_group():
    today, pilot = make_cases(MAIN_SEED)

    def average(cases):
        days = [c.shipped for c in cases if c.shipped is not None]
        return sum(days) / len(days)

    assert average(pilot) < average(today)  # the weekly report looks good


def test_the_rule_does_not_start_the_held_group():
    today, pilot = make_cases(MAIN_SEED)
    answers = rule.decide(today, pilot)
    assert answers["free"] == "hold"
    assert [answers[g] for g in ("covered", "approval", "copay")] == ["start"] * 3
