"""The hard rule, on cases worked out by hand. The sums are in the comments."""
import pytest
from helpers import book, college, person, work

from promise.choose import Choices, choose

NEXT_FRI = "2026-10-16"


def result(b, **choices):
    plan = choose(b, Choices(**choices))
    return {r.id: (r.status, r.person) for r in plan.rows}


def test_a_date_moves_only_when_there_is_still_time_for_notice():
    items = [work("a", 12, to=NEXT_FRI), work("b", 12)]  # 24 h due Friday, 20 h to do them
    # Friday is 4 working days after Monday, so 4 days of notice still fits and 5 does not.
    assert result(book([person()], [college(notice=4)], items)) == {"a": ("moved", "Ana"), "b": ("on time", "Ana")}
    late = result(book([person()], [college(notice=5)], items))
    assert sorted(s for s, _ in late.values()) == ["late", "on time"]


def test_the_lower_risk_date_moves_even_when_it_moves_further():
    items = [work("low", 12, to="2026-10-23", risk="low"),  # 1 x 10 days = 10
             work("high", 12, to=NEXT_FRI, risk="high")]  # 3 x 5 days = 15
    assert result(book([person()], [college()], items))["low"][0] == "moved"
    items[0] = work("low", 12, to="2026-10-30", risk="medium")  # 2 x 15 days = 30
    assert result(book([person()], [college()], items))["high"][0] == "moved"


def test_a_legal_date_beats_a_high_risk_contract_date():
    b = book([person()], [college()], [work("law", 12, set_by="law", risk="low"), work("deal", 12, risk="high")])
    assert result(b) == {"law": ("on time", "Ana"), "deal": ("late", "Ana")}


def test_an_open_incident_beats_a_legal_date():
    b = book([person()], [college()], [work("fire", 12, set_by="incident", risk="low"),
                                       work("law", 12, set_by="law", risk="high")])
    assert result(b) == {"fire": ("on time", "Ana"), "law": ("late", "Ana")}


def test_a_colleague_takes_over_only_if_the_handover_fits():
    items = [work("a", 12, to=NEXT_FRI), work("b", 12)]
    team = [person(), person("Ben", knows="North")]
    # 12 + 8 = 20 h fits Ben's week, 12 + 9 = 21 h does not.
    fits = result(book(team, [college(handover=8)], items))
    assert {s for s, _ in fits.values()} == {"on time"} and {p for _, p in fits.values()} == {"Ana", "Ben"}
    assert result(book(team, [college(handover=9)], items))["a"][0] == "moved"


def test_someone_without_an_account_waits_for_access():
    items = [work("a", 12, to=NEXT_FRI), work("b", 12)]
    team = [person(), person("Ben", knows="")]
    # Access after 2 days leaves 3 x 4 = 12 h before Friday ends. After 3 days it leaves 8.
    assert result(book(team, [college(access=2)], items))["a"][0] == "on time"
    assert result(book(team, [college(access=3)], items))["a"][0] == "moved"


def test_a_wednesday_date_gives_three_days_not_five():
    for hours, status in ((12, "on time"), (12.5, "late")):
        b = book([person()], [college()], [work("a", hours, due="2026-10-07")])
        assert result(b)["a"][0] == status


def test_work_that_starts_later_cannot_use_hours_before_that():
    b = book([person()], [college()], [work("a", 8, start="2026-10-08"), work("b", 12, due="2026-10-07")])
    assert {s for s, _ in result(b).values()} == {"on time"}
    b = book([person()], [college()], [work("a", 8.5, start="2026-10-08")])
    assert result(b)["a"][0] == "late"


def test_nobody_checks_their_own_fix():
    team = [person(), person("Ben")]
    b = book(team, [college()], [work("retest", 4, not_by="Ana")])
    assert result(b)["retest"] == ("on time", "Ben")
    b = book(team[:1], [college()], [work("retest", 4, not_by="Ana")])
    assert result(b)["retest"] == ("nobody", "")


def test_outside_help_is_bought_only_inside_the_budget_and_only_when_needed():
    team = [person(), person("Firm", rate=200)]
    items = [work("a", 12), work("b", 12, owner="Ana")]
    assert "late" in {s for s, _ in result(book(team, [college()], items), budget=2399).values()}
    plan = choose(book(team, [college()], items), Choices(budget=9000))
    assert plan.spend == 2400 and {r.status for r in plan.rows} == {"on time"}
    assert choose(book(team, [college()], items[:1]), Choices(budget=9000)).spend == 0


def test_extra_hours_are_used_only_as_far_as_needed():
    b = book([person()], [college()], [work("a", 12), work("b", 12)])
    assert "late" in {s for s, _ in result(b, extra_hours=3).values()}
    plan = choose(b, Choices(extra_hours=6))
    assert {r.status for r in plan.rows} == {"on time"} and plan.extra == pytest.approx(4)


def test_the_answers_a_college_gives_change_the_plan():
    b = book([person()], [college(notice=4)], [work("a", 12, to=NEXT_FRI), work("b", 12, to=NEXT_FRI, risk="high")])
    assert result(b)["a"][0] == "moved"
    refused = result(b, dates={"a": "keep"})
    assert refused["a"][0] == "on time" and refused["b"][0] == "moved"
    both = result(b, dates={"a": "keep", "b": "keep"})
    assert both == {"a": ("late", "Ana"), "b": ("on time", "Ana")}  # b carries the higher risk
    assert result(b, dates={"a": "agreed"})["a"] == ("agreed", "Ana")
    assert result(b, dates={"a": "stop"}) == {"a": ("stopped", ""), "b": ("on time", "Ana")}


def test_asking_after_the_notice_period_is_the_directors_call():
    b = book([person()], [college(notice=5)], [work("a", 12, to=NEXT_FRI), work("b", 12)])
    assert result(b, dates={"a": "ask"})["a"][0] == "moved"


def test_a_college_that_refuses_more_hours_gets_what_it_bought():
    items = [work("a", 8), work("b", 8, risk="high")]
    b = book([person()], [college(left=10)], items)
    assert {s for s, _ in result(b).values()} == {"on time"}  # until they answer, the plan assumes yes
    assert result(b, funding={"North": "no"}) == {"a": ("nobody", ""), "b": ("on time", "Ana")}


def test_a_late_item_is_finished_as_early_as_the_other_dates_allow():
    b = book([person()], [college()], [work("a", 20, risk="high"), work("b", 4, risk="low"),
                                       work("c", 16, due=NEXT_FRI, risk="high")])
    row = next(r for r in choose(b, Choices()).rows if r.id == "b")
    assert (row.status, row.finish.isoformat()) == ("late", "2026-10-12")


def test_a_missed_legal_date_is_healed_before_a_contract_date_is_spared():
    # The law item cannot fit by Monday. It can be done on Friday 9 October only if the other one moves.
    b = book([person()], [college()], [work("law", 20, due="2026-10-05", set_by="law"),
                                       work("deal", 8, due="2026-10-13", to=NEXT_FRI)])
    rows = {r.id: r for r in choose(b, Choices()).rows}
    assert rows["law"].status == "late" and rows["law"].finish.isoformat() == "2026-10-09"
    assert rows["deal"].status == "on time"
    b = book([person()], [college()], [work("law", 20, due="2026-10-05", set_by="law"),
                                       work("deal", 12, due="2026-10-13", to=NEXT_FRI)])
    rows = {r.id: r for r in choose(b, Choices()).rows}
    assert rows["law"].finish.isoformat() == "2026-10-09" and rows["deal"].status == "moved"


def test_incident_and_legal_work_goes_ahead_even_if_nobody_pays():
    items = [work("fire", 8, set_by="incident"), work("law", 4, set_by="law"), work("deal", 4, risk="high")]
    b = book([person()], [college(left=10)], items)
    rows = result(b, funding={"North": "no"})
    assert rows["fire"][0] == rows["law"][0] == "on time" and rows["deal"][0] == "nobody"  # 12 of 10 h are used
