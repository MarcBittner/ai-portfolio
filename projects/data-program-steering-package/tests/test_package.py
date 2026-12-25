"""Hand-worked cases for dates, prices and margins, and what must hold for each package of the sample."""
import copy
from datetime import date

import pytest
import yaml

from steeringpack.main import SAMPLE, SAMPLE_TEXT
from steeringpack.model import Program
from steeringpack.package import Planner, best, given_up, lapsed, last_notice_day, pass_week, way_out
from steeringpack.schedule import Unplannable, date_of, day_number

SMALL = {
    "name": "Small", "today": "2027-03-01",
    "contract": {"fee": 10000, "spent": 5000, "margin_floor": 30, "client_reserve": 5000, "notice_days": 5,
                 "meeting": "2027-03-04", "signing_days": 5},
    "roles": {"de": {"name": "Engineers", "people": 2, "cost": 50, "bill": 100}},
    "items": {"load": {"name": "Load", "layer": "bronze", "role": "de", "effort": 4}},
    "milestones": {"end": {"name": "the end", "due": "2027-03-05", "needs": ["load"]}},
    "events": {"access": {
        "name": "Late access", "detail": "", "cause": "client", "happened": "2027-02-24", "earliest": {"load": 5},
        "options": {"wait": {"name": "Wait"}, "claim": {"name": "Claim", "charge": "standing time"}}}},
}


def small(**changes) -> Program:
    raw = copy.deepcopy(SMALL)
    for path, value in changes.items():
        *way, last = path.split("__")
        spot = raw
        for step in way:
            spot = spot[step]
        spot[last] = value
    return Program(**raw)


def test_weekends_are_skipped():
    friday = date(2027, 3, 5)
    assert date_of(friday, 1) == date(2027, 3, 8)
    assert date_of(friday, 6) == date(2027, 3, 15)
    assert day_number(friday, date(2027, 3, 8)) == 1
    assert day_number(friday, date(2027, 3, 7)) == 1  # a Sunday counts as the Monday after
    assert day_number(date(2027, 3, 8), friday) == -1


def test_two_people_need_two_days_for_four_person_days():
    o = Planner(small(events__access__earliest={})).outcome({"access": "wait"})
    assert (o.schedule.start["load"], o.schedule.end["load"]) == (0, 1)
    assert o.cost_to_go == 2 * 2 * 50


def test_standing_time_is_charged_at_the_billing_rate_and_counts_as_revenue():
    # Without the event the team leaves after day 2, with it after day 7: 5 days x 2 people x $100.
    o = Planner(small()).outcome({"access": "claim"})
    assert o.ask == 1000
    assert o.cost_to_go == 7 * 2 * 50
    assert o.margin == pytest.approx(100 * (10000 + 1000 - 5000 - 700) / 11000)
    assert o.late == {"end": 2}  # ends Tue 9 March, due Fri 5 March


def test_no_standing_time_when_other_work_fills_the_gap():
    items = SMALL["items"] | {"other": {"name": "Other", "layer": "bronze", "role": "de", "effort": 20}}
    assert Planner(small(items=items)).outcome({"access": "claim"}).ask == 0


def test_the_last_day_for_the_notice_still_counts():
    # Wednesday 24 February plus 5 working days is Wednesday 3 March.
    for today, gone in [("2027-03-03", False), ("2027-03-04", True)]:
        p = small(today=today)
        assert lapsed(p, p.events["access"], "standing time") is gone
    o = Planner(small(today="2027-03-04")).outcome({"access": "claim"})
    assert o.ask == 0 and "claim" in o.broken


def picks(**changes):
    return {"access": "extract_claim", "acquired": "later", "duplicates": "waiver", "spend": "now"} | changes


def test_added_work_is_priced_from_its_person_days():
    o = Planner(SAMPLE).outcome(picks())
    assert o.asks == {"access": 6 * 1400, "acquired": (8 + 14) * 1400 + 6 * 1350}


def test_overage_stops_on_the_day_the_correction_is_finished():
    assert Planner(SAMPLE).outcome(picks()).overage == pytest.approx(2600)  # five days of one engineer
    late = Planner(SAMPLE).outcome(picks(spend="after"))
    assert late.overage == pytest.approx(2600 / 5 * (9 + 7 + 5))


def test_every_schedule_keeps_people_gates_and_start_days():
    for p in (SAMPLE, pass_week(SAMPLE)):
        for o in Planner(p).all():
            for i, w in o.work.items():
                assert all(o.schedule.start[i] > o.schedule.end[a] for a in w.after if o.schedule.end[i] >= 0)
                assert o.schedule.end[i] < 0 or o.schedule.start[i] >= w.earliest
                days = o.schedule.end[i] - o.schedule.start[i] + 1
                assert o.schedule.end[i] < 0 or w.effort <= days * w.people
            for r, role in p.roles.items():
                for day in range(o.end):
                    before = sum(w.effort for i, w in o.work.items() if w.role == r and 0 <= o.schedule.end[i] <= day)
                    assert before <= role.people * (day + 1)


def test_gold_waits_for_the_quality_rule_or_the_waiver():
    planner = Planner(SAMPLE)
    fixed, waived = planner.outcome(picks(duplicates="fix")), planner.outcome(picks())
    assert fixed.work["customers"].effort == waived.work["customers"].effort + 6
    assert fixed.schedule.start["revenue"] > fixed.schedule.end["customers"]
    assert waived.schedule.start["revenue"] >= 4  # the meeting is on day 3
    assert waived.milestones["close"] >= waived.schedule.end["rebuild"]


def test_the_suggestion_is_the_best_of_all_packages():
    outcomes = Planner(SAMPLE).all()
    assert len(outcomes) == 4 * 5 * 2 * 3
    top = best(SAMPLE, outcomes, "margin")
    rivals = [o for o in outcomes if not o.broken and given_up(SAMPLE, o.picks) == 0]
    assert not top.broken and top.profit == max(o.profit for o in rivals)
    assert best(SAMPLE, outcomes, "client").ask == min(o.ask for o in rivals)


def test_a_smaller_reserve_drops_the_smaller_claim():
    raw = yaml.safe_load(SAMPLE_TEXT)
    raw["contract"]["client_reserve"] = 45000
    p = Program(**raw)
    top = best(p, Planner(p).all(), "margin")
    assert top.picks["access"] == "extract" and top.asks == {"acquired": 38900}


def test_a_week_without_an_answer_costs_the_claim_and_two_weeks_cost_the_date():
    one = pass_week(SAMPLE)
    assert one.today == date(2027, 3, 8) and one.contract.meeting == date(2027, 3, 11)
    staff = 5 * (3 * 760 + 2 * 720 + 880 + 840)
    assert one.contract.spent == SAMPLE.contract.spent + staff + 2600
    assert one.items["crm"].effort == 0 and one.items["erp"].effort == 8 and one.items["env"].effort == 4
    assert one.events["access"].earliest == {"erp": 5}
    assert lapsed(one, one.events["access"], "added work")
    assert best(one, Planner(one).all(), "margin").picks["access"] == "extract"
    two = pass_week(one)
    outcomes = Planner(two).all()
    assert all(o.broken for o in outcomes)
    ways = way_out(two, outcomes)
    assert [w["value"] for w in ways] == ["2027-04-12"]
    two.milestones["pack"].due = date(2027, 4, 12)
    assert any(not o.broken for o in Planner(two).all())


def test_passing_a_week_leaves_the_program_before_untouched():
    before = SAMPLE.model_dump_json()
    pass_week(SAMPLE)
    assert SAMPLE.model_dump_json() == before


def test_work_nobody_can_do_and_circles_are_named():
    with pytest.raises(Unplannable, match="Load"):
        Planner(small(roles__de__people=0)).all()
    items = {i: {"name": i, "layer": "bronze", "role": "de", "effort": 1, "after": [a]} for i, a in [("load", "x"), ("x", "load")]}
    with pytest.raises(Unplannable, match="circle"):
        Planner(small(items=items)).all()


@pytest.mark.parametrize(("path", "value", "says"), [
    ("items__load__after", ["nothing"], "nothing"),
    ("today", "2027-03-06", "working day"),
    ("contract__fee", 0, "more than 0"),
    ("events__access__cause", "us", "our own mistake"),
    ("milestones__end__needs", ["gone"], "gone"),
])
def test_a_program_that_makes_no_sense_is_refused(path, value, says):
    with pytest.raises(ValueError, match=says):
        small(**{path: value})


def test_a_due_date_on_a_weekend_means_the_friday_before():
    # The load ends on Tue 9 March. Due on Sat 6 March it is 2 working days late, as if due on Fri 5 March.
    assert Planner(small(milestones__end__due="2027-03-06")).outcome({"access": "wait"}).late == {"end": 2}
    p = small(milestones__end__due="2027-03-06")
    assert [w["value"] for w in way_out(p, Planner(p).all())] == ["2027-03-09"]


def test_the_notice_for_something_that_happened_on_a_weekend_is_not_stretched():
    # Five working days after Saturday 27 February are Monday 1 to Friday 5 March.
    for happened in ("2027-02-26", "2027-02-27", "2027-02-28"):
        p = small(events__access__happened=happened)
        assert last_notice_day(p, p.events["access"]) == date(2027, 3, 5)


def test_the_suggestion_does_not_waive_our_own_quality_fault_for_a_small_gain():
    outcomes = Planner(SAMPLE).all()
    top = best(SAMPLE, outcomes, "margin")
    waived = next(o for o in outcomes if o.picks == {**top.picks, "duplicates": "waiver"})
    assert top.picks["duplicates"] == "fix" and not waived.broken
    assert round(waived.profit - top.profit) == 320


def test_a_week_does_not_count_extra_work_twice_and_accepts_dropped_work():
    event = SMALL["events"]["access"]
    p = small(items__load__effort=20, events__access=event | {"earliest": {}, "extra": {"load": 10}})
    one = pass_week(p)  # 30 person-days, less 5 days of 2 people
    assert one.items["load"].effort + one.events["access"].extra["load"] == 20
    two = pass_week(pass_week(one))
    assert two.items["load"].effort + two.events["access"].extra["load"] == 0
    other = {"name": "Other", "layer": "bronze", "role": "de", "effort": 3}
    p = small(items=SMALL["items"] | {"other": other}, events__access=event | {"drop": ["other"]})
    assert "other" not in Planner(pass_week(p)).outcome({"access": "wait"}).work


def test_a_week_works_on_what_an_event_added():
    event = SMALL["events"]["access"]
    more = {"name": "More", "layer": "bronze", "role": "de", "effort": 15}
    p = pass_week(small(events__access=event | {"add": {"more": more}}))
    assert p.events["access"].add["more"].effort == 5


def test_no_offer_to_accept_a_loss_and_an_offered_margin_works():
    p = small(contract__spent=20000, milestones__end__due="2027-04-30")
    assert way_out(p, Planner(p).all()) == []
    p = small(contract__spent=8000, milestones__end__due="2027-04-30")
    offer = way_out(p, Planner(p).all())[0]
    p.contract.margin_floor = offer["value"]
    assert any(not o.broken for o in Planner(p).all())


def test_the_standing_time_is_worth_little_when_the_team_fills_the_wait():
    # Three data engineers stay one day longer than without the event: 3 x $1,400.
    o = Planner(SAMPLE).outcome(picks(access="claim", duplicates="fix"))
    assert o.asks["access"] == 4200 and o.late["pack"] == 1
