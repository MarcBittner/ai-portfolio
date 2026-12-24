from datetime import date

import pytest
from helpers import book, college, person, work

from promise.answer import Request, answer
from promise.choose import Choices, choose
from promise.explain import calls, can_move, money, shortage, unmanaged
from promise.sample import monday, sample
from promise.tables import parse_book

NEXT_FRI = "2026-10-16"
SAMPLE = parse_book(**sample(date(2026, 10, 5)))


def test_the_shortage_names_the_work_the_people_and_the_gap():
    team = [person(), person("Ben", hours=10), person("Cy", skills="scans", hours=40)]
    b = book(team, [college()], [work("a", 12), work("b", 24), work("c", 5, needs="scans"), work("d", 9, due=NEXT_FRI)])
    s = shortage(b, Choices())  # 36 h due Friday, Ana 20 + Ben 10
    assert (s["short"], s["need"], s["room"], s["people"], s["work"]) == (6, 36, 30, ["Ana", "Ben"], ["a", "b"])
    assert shortage(b, Choices(extra_hours=3)) is None
    assert shortage(b, Choices(dates={"a": "stop"})) is None


def test_if_nobody_decides_owners_work_in_order_of_date():
    b = book([person(), person("Ben")], [college()], [work("a", 12, due="2026-10-08"), work("b", 12), work("c", 4)])
    u = unmanaged(b, Choices())  # 12 h done on Wednesday, b on the next Monday, c after it. Ben sits idle.
    assert u["missed"] == ["b", "c"] and u["people"]["Ana"]["short"] == 8 and u["people"]["Ben"]["short"] == 0


def test_if_nobody_decides_work_that_changes_hands_still_costs_a_handover():
    b = book([person(), person("Ben", skills="scans", knows="")], [college(handover=3)],
             [work("a", 4), work("b", 4, needs="scans")])  # Ana owns b and cannot scan, so Ben takes it over
    assert unmanaged(b, Choices())["handover"] == 3


def test_the_shortage_says_team_when_outside_help_could_do_it_too():
    b = book([person(), person("Firm", rate=200)], [college()], [work("a", 24)])
    assert "On the team, only Ana can do it" in shortage(b, Choices())["text"]


def test_bought_hours_run_out_on_the_day_the_plan_uses_them_up():
    b = book([person()], [college(left=10)], [work("a", 8), work("b", 8)])
    gap = money(b, choose(b, Choices()), b.colleges["North"])
    # 4 h a day: 8 on Tuesday, 12 on Wednesday
    assert (gap["hours"], gap["cost"], gap["runs_out"].isoformat()) == (6, 600, "2026-10-07")


def test_work_outside_the_contract_is_named():
    b = book([person(skills="scans")], [college()], [work("a", 5, needs="scans")])
    call, = calls(b, choose(b, Choices()), Choices())
    assert call["kind"] == "money" and "does not cover scans" in call["text"] and "$500" in call["title"]


def test_every_date_says_whether_it_can_move_and_why():
    b = book([person()], [college(notice=5)], [
        work("law", 1, set_by="law"), work("none", 1), work("late", 1, to=NEXT_FRI),
        work("yes", 1, due="2026-10-13", to=NEXT_FRI), work("ours", 1, set_by="us", to=NEXT_FRI)])
    said = {i.id: can_move(b, i) for i in b.work}
    assert said["law"].startswith("No: set by law") and said["none"] == "No: no later date allowed"
    assert said["late"] == "No: notice was due by Fri 2 Oct"
    assert said["yes"] == "Yes, to Fri 16 Oct if told by Tue 6 Oct"
    assert said["ours"].startswith("Yes")


def ask(b, hours, by, needs="policy", choices=None):
    return answer(b, choices or Choices(), Request(college="North", work="New work", needs=needs, hours=hours, by=by))


def test_a_new_promise_is_yes_later_or_no():
    b = book([person()], [college(notice=4)], [work("a", 12, to=NEXT_FRI)])
    assert ask(b, 8, "2026-10-09")["verdict"] == "yes"  # 12 + 8 = 20
    later = ask(b, 9, "2026-10-09")
    assert later["verdict"] == "later" and later["date"] == "2026-10-16"
    assert [p["id"] for p in later["pushes"]] == ["a"]
    assert ask(b, 70, "2026-10-09")["verdict"] == "no"  # 80 h in four weeks, 12 taken
    assert ask(b, 1, "2026-10-09", needs="scans")["verdict"] == "nobody"


def test_a_new_promise_is_checked_against_the_contract_too():
    b = book([person(skills="policy;scans")], [college(left=15)], [work("a", 12)])
    assert "2 h more" in ask(b, 5, "2026-10-09")["contract"]
    assert "does not cover scans" in ask(b, 1, "2026-10-09", needs="scans")["contract"]
    assert ask(b, 3, "2026-10-09")["contract"] == ""


@pytest.mark.parametrize(("day", "starts"), [((2026, 10, 5), "2026-10-05"), ((2026, 10, 6), "2026-10-12"),
                                             ((2026, 10, 11), "2026-10-12"), ((2026, 10, 12), "2026-10-12")])
def test_no_date_in_the_sample_is_past_when_it_is_opened(day, starts):
    assert monday(date(*day)).isoformat() == starts


def moved_missed(**c):
    choices = Choices(**c)
    plan = choose(SAMPLE, choices)
    assert plan.proven
    status = {s: [r.id for r in plan.rows if r.status == s] for s in ("moved", "late", "nobody")}
    return status["moved"], status["late"] + status["nobody"], plan


def test_the_story_the_sample_tells():
    left_alone = unmanaged(SAMPLE, Choices())
    assert left_alone["missed"] == ["BT-2", "BT-3", "AF-1", "AF-3", "FW-1"] and left_alone["fixed"] == 3
    assert shortage(SAMPLE, Choices())["short"] == 6
    assert moved_missed()[:2] == (["EH-1", "FW-1"], [])
    refused = moved_missed(dates={"EH-1": "keep"})
    assert refused[:2] == (["FW-1"], ["EH-1"])
    helped = moved_missed(dates={"EH-1": "keep"}, budget=1_000_000)
    assert helped[:2] == ([], []) and helped[2].spend == 24 * 290
