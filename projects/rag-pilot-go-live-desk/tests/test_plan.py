"""Which changes to make first. The judge is a hand-written table, so the best plan is known beforehand."""
from golive.models import KNOBS, Settings, Team
from golive.plan import Outcome, choose, days_between

BASE = Settings().model_dump()
EFFORT = {k: {str(o): 1.0 for o in options} for k, options in KNOBS.items()}
EFFORT["permission"]["before"] = 3.0
TEAMS = [Team(name="Branch", people=300), Team(name="Credit", people=30)]
ASKED = {"b1": "Branch", "c1": "Credit"}


def judge(config):
    """Branch needs keyword search. Credit needs the filter before search. Eight passages cost too much."""
    failed = set()
    if config["search"] == "vector":
        failed.add("b1")
    if config["permission"] != "before":
        failed.add("c1")
    return Outcome(failed=failed, cost=900 if config["passages"] == 8 else 100)


def pick(days_left, judge=judge, ceiling=500, allowed=lambda config: True):
    return choose(BASE, EFFORT, TEAMS, ASKED, judge, days_left, ceiling, allowed)


def test_days_count_only_what_differs_from_the_pilot():
    assert days_between(BASE, BASE, EFFORT) == 0
    assert days_between(BASE, {**BASE, "search": "both", "permission": "before"}, EFFORT) == 4


def test_short_deadline_opens_the_larger_team_and_names_the_price_of_the_rest():
    p = pick(3)
    assert p.by_date.config["search"] == "keyword" and p.by_date.config["permission"] == BASE["permission"]
    assert p.by_date.days == 1 and p.by_date.people == 300
    assert p.full.days == 4 and p.full.people == 330


def test_more_days_change_the_advice():
    p = pick(4)
    assert p.by_date.config == p.full.config and p.by_date.people == 330


def test_no_days_left_means_nobody_opens():
    assert pick(0).by_date.people == 0 and pick(0).by_date.days == 0


def test_cost_ceiling_is_a_wall_and_the_price_is_still_shown():
    def needs_eight(config):
        return Outcome(failed=set() if config["passages"] == 8 else {"b1", "c1"},
                       cost=900 if config["passages"] == 8 else 100)
    p = pick(10, needs_eight)
    assert p.full is None and p.by_date.people == 0
    assert p.over_ceiling.cost == 900
    assert pick(10, needs_eight, ceiling=1000).full.cost == 900


def test_question_no_setting_can_fix_is_named():
    def stuck(config):
        o = judge(config)
        return Outcome(failed=o.failed | {"c1"}, cost=o.cost)
    p = pick(10, stuck)
    assert p.full is None and p.stuck == ["c1"] and p.by_date.people == 300


def test_team_nobody_asked_a_question_for_does_not_open():
    p = choose(BASE, EFFORT, [*TEAMS, Team(name="Yard", people=999)], ASKED, judge, 10, 500, lambda config: True)
    assert p.by_date.people == 330


def test_pilot_over_the_ceiling_opens_for_nobody():
    p = pick(0, lambda config: Outcome(failed=set(), cost=900))
    assert p.by_date.config == BASE and p.by_date.people == 0


def test_security_rule_is_a_wall_whatever_the_questions_say():
    def easy(config):
        return Outcome(failed=set(), cost=100)
    assert pick(0, easy).by_date.people == 330
    strict = pick(2, easy, allowed=lambda c: c["permission"] == "before")
    assert strict.by_date.config == BASE and strict.by_date.people == 0
    assert strict.full.config["permission"] == "before" and strict.full.days == 3
