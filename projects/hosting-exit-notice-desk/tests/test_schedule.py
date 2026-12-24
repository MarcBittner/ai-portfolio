from datetime import date

import pytest
from helpers import env, plan
from pydantic import ValidationError

from exitdesk.schedule import simulate


def off(p, name, runs=50):
    s = simulate(p, runs)
    days = set(s.off_dates(name))
    assert len(days) == 1, "every run should be the same in a plan with no slips"
    return days.pop()


def test_cutover_is_the_saturday_the_build_ends_and_the_old_copy_goes_after_the_bake():
    # Weeks 0-3 are worked, cutover Sat 30 Jan, Sunday 31 Jan + 14 days = 14 Feb.
    assert off(plan(), "A") == date(2027, 2, 14)


def test_two_clients_that_need_the_same_engineer_wait_for_each_other():
    p = plan(environments=[env("A", 4), env("B", 3)])
    assert off(p, "A") == date(2027, 2, 14)
    assert off(p, "B") == date(2027, 3, 7)  # weeks 4-6, cutover 20 Feb


def test_order_decides_who_waits():
    p = plan(environments=[env("B", 3), env("A", 4)])
    assert off(p, "B") == date(2027, 2, 7)
    assert off(p, "A") == date(2027, 3, 7)


def test_a_started_client_keeps_its_people_whatever_the_order():
    p = plan(environments=[env("B", 3), env("A", 4, started=True)])
    assert off(p, "A") == date(2027, 2, 14)


def test_one_cutover_per_weekend():
    p = plan(team={"cloud": {"us": 2, "india": 0}}, environments=[env("A", 4), env("B", 4)])
    assert off(p, "A") == date(2027, 2, 14)
    assert off(p, "B") == date(2027, 2, 21)


def test_a_freeze_pushes_the_cutover_to_the_first_weekend_after_it():
    frozen = [{"start": "2027-01-25", "end": "2027-02-14"}]
    p = plan(environments=[env("A", 4, freezes=frozen)])
    assert off(p, "A") == date(2027, 3, 7)  # cutover Sat 20 Feb
    p.environments[0].freeze_lifted = True
    assert off(p, "A") == date(2027, 2, 14)


def test_a_freeze_that_starts_on_the_sunday_blocks_that_weekend():
    p = plan(environments=[env("A", 4, freezes=[{"start": "2027-01-31", "end": "2027-01-31"}])])
    assert off(p, "A") == date(2027, 2, 21)


def test_a_client_that_only_us_staff_may_touch_cannot_use_india():
    team = {"cloud": {"us": 1, "india": 1}}
    p = plan(team=team, environments=[env("A", 4, us_only=True), env("B", 4, us_only=True)])
    assert off(p, "B") == date(2027, 3, 14)  # weeks 4-7
    p = plan(team=team, environments=[env("A", 4), env("B", 4, us_only=True)])
    assert off(p, "B") == date(2027, 2, 21)  # A takes India, B starts at once, next free weekend


def test_shared_service_must_be_across_first():
    team = {"cloud": {"us": 2, "india": 0}}
    p = plan(team=team, environments=[env("A", 2, after="Feeds"), env("Feeds", 4)])
    assert off(p, "A") == date(2027, 2, 28)  # weeks 4-5, cutover 13 Feb


def test_other_work_holds_people_until_it_ends_or_is_paused():
    work = [{"name": "Portal", "end": "2027-01-17", "us": {"cloud": 1}, "cost_per_week": 1000, "can_pause": True}]
    p = plan(work=work)
    assert off(p, "A") == date(2027, 2, 28)  # free from week 2
    p.work[0].paused = True
    assert off(p, "A") == date(2027, 2, 14)


def test_a_contractor_helps_only_after_the_lead_time():
    p = plan(environments=[env("A", 4), env("B", 4)], extra=[{"skill": "cloud", "site": "us"}])
    assert off(p, "B") == date(2027, 2, 28)  # weeks 2-5


def test_a_client_nobody_can_staff_is_named_and_never_finishes():
    p = plan(environments=[{"name": "A", "weeks": 4, "cloud": 2}])
    s = simulate(p, 20)
    assert s.off_dates("A") == [None] * 20
    assert "A" in s.blocked[0] and "2 cloud" in s.blocked[0].lower()


def test_slips_come_from_the_finished_moves():
    p = plan(finished=[{"name": f"F{i}", "planned": 4, "actual": 6} for i in range(5)])
    assert off(p, "A") == date(2027, 2, 28)  # 4 weeks become 6


def test_same_plan_gives_same_answer_and_reordering_keeps_each_clients_luck():
    finished = [{"name": f"F{i}", "planned": 4, "actual": 4 + i} for i in range(5)]
    wide = {"cloud": {"us": 9, "india": 0}}
    a = plan(team=wide, finished=finished, environments=[env("A", 4), env("B", 9)], cutovers_per_weekend=9)
    b = plan(team=wide, finished=finished, environments=[env("B", 9), env("A", 4)], cutovers_per_weekend=9)
    assert simulate(a, 200).off_dates("A") == simulate(a, 200).off_dates("A") == simulate(b, 200).off_dates("A")
    assert len(set(simulate(a, 200).off_dates("A"))) > 1


@pytest.mark.parametrize("bad, words", [
    ({"environments": [env("A", 4, after="Nobody")]}, "Nobody"),
    ({"environments": [env("A", 4, after="B"), env("B", 4, after="A")]}, "wait for each other"),
    ({"environments": [env("A", 4), env("A", 5)]}, "twice"),
    ({"environments": []}, "at least 1"),
    ({"environments": [env("A", 0)]}, "greater than"),
    ({"finished": [{"name": "F", "planned": 4, "actual": 4}]}, "at least 3"),
    ({"hosting": {"notice_due": "2027-03-01"}}, "notice"),
    ({"hosting": {"term_end": "2036-03-01"}}, "years"),
])
def test_bad_plans_are_refused_in_plain_words(bad, words):
    with pytest.raises(ValidationError, match=words):
        plan(**bad)
