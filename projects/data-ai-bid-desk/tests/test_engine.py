"""Schedules, costs and odds below were worked out on paper first."""
import pytest

from biddesk import engine
from biddesk.bid import BidError, parse

BASE = """
title: Two people
price: 50000
deadline_weeks: 5
least_margin: 20
reserve: 0
roles:
  eng: {label: Engineer, people: 1, day_cost: 1000}
  sci: {label: Scientist, people: 1, day_cost: 1000}
facts:
  sources:
    label: Source systems
    question: How many?
    ask_days: 1
    answers:
      - {label: "4", chance: 50}
      - {label: "8", chance: 50}
designs:
  one: {label: Design one}
tasks:
  load: {label: Load, role: eng, days: 10, by: {sources: [1, 2]}}
  extra: {label: Extra report, role: eng, days: 5, optional: true, loses: No report}
  train: {label: Train, role: sci, days: 10, after: [load]}
"""


def bid(old="", new=""):
    assert old in BASE
    return parse(BASE.replace(old, new) if old else BASE)


def outcome(b, *answers, **kw):
    return next(o for o in engine.outcomes(b, engine.Plan.of(b, **kw)) if o.answers == answers)


def test_schedule_and_cost_by_hand():
    # Engineer: load 0-10, extra 10-15. Scientist: train 10-20. Paid 15 + 10 days = 25,000. 20 days = 4 weeks.
    o = outcome(bid(), 0)
    assert (o.weeks, o.cost) == (4, 25000)
    # 8 sources: load 0-20, extra 20-25, train 20-30 -> 25 + 10 = 35,000 and 6 weeks.
    o = outcome(bid(), 1)
    assert (o.weeks, o.cost) == (6, 35000)


def test_waiting_people_are_paid():
    b = bid("  train:", "  plan: {label: Plan, role: sci, days: 2}\n  train:")
    # The scientist starts on day 0 and ends on day 20: 20 paid days for 12 days of work.
    o = outcome(b, 0)
    assert o.cost == 35000 and o.waiting == {"sci": 8.0}


def test_a_second_person_does_eight_tenths_of_a_person():
    # 10 / 1.8 = 5.56 days to load, 2.78 for the extra; two people are paid for 8.33 days; scientist 10 days.
    o = outcome(bid(), 0, people={"eng": 2, "sci": 1})
    assert o.cost == pytest.approx(2 * 1000 * 15 / 1.8 + 10000)
    assert o.weeks == pytest.approx((10 / 1.8 + 10) / 5)


def test_a_lead_is_paid_to_the_last_day():
    b = bid("  sci: {label", "  lead: {label: Lead, people: 1, day_cost: 500, whole_project: true}\n  sci: {label")
    assert outcome(b, 0).cost == 25000 + 20 * 500


def test_the_client_costs_time_and_no_money():
    b = bid("tasks:", "  # client\ntasks:\n  access: {label: Wait for access, role: client, days: 5}")
    b.tasks["load"].after = ["access"]
    # access 0-5; the engineer does the extra 0-5 meanwhile, then load 5-15, train 15-25.
    o = outcome(b, 0)
    assert o.weeks == 5 and o.cost == 15000 + 10000


def test_reserve_stretches_every_task_we_do():
    assert outcome(bid("reserve: 0", "reserve: 10"), 0).cost == pytest.approx(27500)


def test_odds_by_hand():
    # May cost 50,000 less 20% = 40,000 and take 5 weeks. Four sources fit, eight take 6 weeks.
    s = engine.weigh(bid(), engine.Plan.of(bid()))
    assert s.holds == .5 and s.on_time == .5 and s.on_budget == 1
    assert engine.weigh(bid(), engine.Plan.of(bid(), known={"sources": 0})).holds == 1
    assert engine.weigh(bid(), engine.Plan.of(bid(), known={"sources": 1})).holds == 0


def test_overrun_is_the_average_of_the_cases_that_cost_too_much():
    # Allowed 30,000 x 0.8 = 24,000. The cases cost 25,000 and 35,000: 6,000 over on average.
    b = bid("price: 50000", "price: 30000")
    assert engine.weigh(b, engine.Plan.of(b)).overrun == pytest.approx(6000)
    # Allowed 32,000: only the second case is over, by 3,000. The first must not water that down to 1,500.
    b = bid("price: 50000", "price: 40000")
    assert engine.weigh(b, engine.Plan.of(b)).overrun == pytest.approx(3000)
    assert engine.weigh(bid(), engine.Plan.of(bid())).overrun == 0


def test_cutting_an_optional_task_only():
    b = bid()
    o = outcome(b, 0, cut=["extra"])
    assert o.cost == 20000
    with pytest.raises(BidError, match="Load is not optional"):
        engine.Plan.of(b, cut=["load"])


def test_what_waited_on_a_cut_task_waits_on_what_it_waited_on():
    b = bid()
    b.tasks["train"].after = ["extra"]
    b.tasks["extra"].after = ["load"]
    assert outcome(b, 0, cut=["extra"]).weeks == 4


def test_a_ruled_out_design_does_not_hold():
    b = bid("{label: Design one}", "{label: Design one, not_if: {sources: [1]}}")
    s = engine.weigh(b, engine.Plan.of(b, deadline_weeks=52))
    assert s.holds == .5 and s.possible == .5


def test_questions_rank_by_how_far_the_answer_moves_the_odds():
    more = bid("designs:", "  colour:\n    label: Colour\n    question: Which?\n    answers:\n"
               "      - {label: red, chance: 50}\n      - {label: blue, chance: 50}\ndesigns:")
    q = engine.questions(more, engine.Plan.of(more))
    assert [x["fact"] for x in q] == ["sources", "colour"]
    assert [a["holds"] for a in q[0]["answers"]] == [1, 0]
    assert q[0]["swing"] == pytest.approx(.5) and q[1]["swing"] == 0


def test_verdicts_by_hand():
    b = bid()
    a = engine.advise(b, engine.Plan.of(b, deadline_weeks=6))
    assert a["verdict"] == "fixed"
    # Half the time it fails; a limit of 4 sources would be broken half the time, so a limit is no protection.
    a = engine.advise(b, engine.Plan.of(b))
    assert a["verdict"] == "discovery" and a["discovery"]["days"] == 1
    rare = bid('{label: "4", chance: 50}', '{label: "4", chance: 75}')
    rare.facts["sources"].answers[1].chance = 25
    a = engine.advise(rare, engine.Plan.of(rare))
    assert a["verdict"] == "limits" and a["limits"] == [{"fact": "sources", "allowed": [0]}]
    assert a["limits_broken"] == .25 and a["holds_with_limits"] == 1
    a = engine.advise(b, engine.Plan.of(b, known={"sources": 1}))
    assert a["verdict"] == "decline"


def test_levers_are_real_recalculations():
    b = bid()
    moves = {(x["kind"], x["target"]): x for x in engine.levers(b, engine.Plan.of(b))}
    # Two engineers: load 11.11, train to 21.11 days = 4.2 weeks; cost 2 * 13.89 + 10 = 37,778 <= 40,000.
    assert moves["add", "eng"]["holds"] == 1
    assert ("remove", "eng") not in moves
    assert moves["deadline", ""]["value"] == 6


def test_chances_are_rescaled_and_must_be_usable():
    s = engine.weigh(b := bid('{label: "4", chance: 50}', '{label: "4", chance: 150}'), engine.Plan.of(b))
    assert s.holds == .75


@pytest.mark.parametrize("old, new, says", [
    ("role: sci", "role: cook", "train: no role called cook"),
    ("after: [load]", "after: [lod]", "train: waits on lod, which is not a task"),
    ("days: 5,", "days: 5, after: [train],", None),
    ("by: {sources: [1, 2]}", "by: {sources: [1]}", "load: sources has 2 answers but 1 factors"),
    ("by: {sources: [1, 2]}", "by: {size: [1, 2]}", "load: no fact called size"),
    ("price: 50000", "price: free", "price"),
    ("title: Two people", "title: &a Two\nnote: *a", "aliases"),
    ("days: 10, after", "days: 10, afterr", "afterr"),
])
def test_a_bad_bid_says_where(old, new, says):
    if says is None:
        assert parse(BASE.replace(old, new))
        return
    with pytest.raises(BidError) as e:
        parse(BASE.replace(old, new))
    assert any(says in p for p in e.value.problems), e.value.problems


def test_a_circle_of_tasks_is_refused():
    with pytest.raises(BidError) as e:
        parse(BASE.replace("by: {sources: [1, 2]}", "after: [train]"))
    assert "wait on each other: load, train" in e.value.problems[0]


def test_the_limit_least_likely_to_be_broken_wins():
    # Both facts alone can repair the bid; "speed" is broken 10% of the time, "sources" 25%.
    b = bid('{label: "4", chance: 50}', '{label: "4", chance: 75}')
    b.facts["sources"].answers[1].chance = 25
    w = engine.Weighed(.75, 1, 1, 1, 0, 0, rows=[])
    more = bid("designs:", "  speed:\n    label: Speed\n    question: Fast?\n    answers:\n"
               "      - {label: fast, chance: 90}\n      - {label: slow, chance: 10}\ndesigns:")
    more.facts["sources"].answers[0].chance, more.facts["sources"].answers[1].chance = 75, 25
    case = engine.Outcome((0, 0), True, 1, 1, {}, {})
    w.rows = [(p, engine.replace(case, answers=a), ok) for p, a, ok in (
        (.675, (0, 0), True), (.225, (1, 0), False), (.075, (0, 1), False), (.025, (1, 1), False))]
    # Without slow: .675/.9 = 75%, not enough. Without eight sources: .675/.75 = 90%.
    rows, broken, holds = engine.limits(more, engine.Plan.of(more), w)
    assert rows == [{"fact": "sources", "allowed": [0]}] and broken == .25 and holds == .9


def test_waiting_counts_each_person():
    b = bid("  train:", "  plan: {label: Plan, role: sci, days: 2}\n  train:")
    # Two scientists: plan ends at 2 / 1.8 = 1.11, train starts at 10. Two people wait 8.89 days each.
    assert outcome(b, 0, people={"sci": 2}).waiting["sci"] == pytest.approx(2 * (10 - 2 / 1.8), abs=1e-5)
