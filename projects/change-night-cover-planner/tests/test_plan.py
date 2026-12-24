"""Small weeks with one right answer, worked out by hand. Night 0 is Monday, night 6 is Sunday."""
from datetime import date, timedelta

import pytest

from nightcover.models import Change, Drill, OnCall, Person, System, Week
from nightcover.planner import make_plan, message, suggest

MON = date(2026, 6, 15)
RECENT, OLD = MON - timedelta(days=30), MON - timedelta(days=200)


def system(id_="db", nights=(0, 1, 2, 3, 4, 5, 6), skills=None, **kw):
    return System(**{"id": id_, "name": id_.upper(), "customers": True, "nights": list(nights), "restore_tested": RECENT,
                     "runbook_tested": RECENT, "skills": skills or {"ann": 2}, **kw})


def change(id_, system="db", hours=4, due=None, **kw):
    return Change(id=id_, title=id_, system=system, hours=hours, due=None if due is None else MON + timedelta(days=due), **kw)


def week(systems, changes, oncall=None, people=None, **kw):
    people = people or [Person(id=p, name=p.title(), hours=20) for p in ("ann", "bob", "cy")]
    oncall = oncall or [("ann", "bob")] * 7
    return Week(monday=MON, people=people, systems=systems, changes=changes,
                oncall=[OnCall(first=a, second=b) for a, b in oncall], **kw)


def nights(p):
    return {k: v.night for k, v in p.changes.items()}


def reasons(p, id_, night):
    return " ".join(p.changes[id_].nights[night].against)


def test_a_change_goes_on_the_first_night_when_someone_on_call_can_undo_it():
    p = make_plan(week([system()], [change("a")]))
    assert nights(p) == {"a": 0} and p.changes["a"].doer == "ann" and p.changes["a"].undo == ["ann"]


def test_no_one_on_call_who_can_undo_it_blocks_the_night():
    # Ann is on call on Friday only
    calls = [("bob", "cy")] * 7
    calls[4] = ("cy", "ann")
    p = make_plan(week([system()], [change("a")], calls))
    assert nights(p) == {"a": 4}
    assert "Bob and Cy" in reasons(p, "a", 0) and "bring DB back" in reasons(p, "a", 0)


def test_runbook_helps_only_when_it_was_tried_in_the_last_180_days():
    s = {"ann": 2, "bob": 1}
    calls = [("bob", "cy")] * 7
    assert nights(make_plan(week([system(skills=s)], [change("a")], calls))) == {"a": 0}
    old = make_plan(week([system(skills=s, runbook_tested=OLD)], [change("a")], calls))
    assert nights(old) == {"a": None} and "runbook" in reasons(old, "a", 0)
    edge = make_plan(week([system(skills=s, runbook_tested=MON - timedelta(days=180))], [change("a")], calls))
    assert nights(edge) == {"a": 0} and edge.changes["a"].nights[1].against


def test_restore_not_tested_for_90_days_blocks():
    p = make_plan(week([system(restore_tested=MON - timedelta(days=91))], [change("a")]))
    assert nights(p) == {"a": None} and "restore" in reasons(p, "a", 0)
    assert nights(make_plan(week([system(restore_tested=None)], [change("a")]))) == {"a": None}


def test_window_freeze_and_leave():
    people = [Person(id="ann", name="Ann", hours=20, off=[2]), Person(id="bob", name="Bob", hours=20)]
    p = make_plan(week([system(nights=[1, 2, 5])], [change("a")], people=people, frozen=[1]))
    assert nights(p) == {"a": 5}
    assert "freeze" in reasons(p, "a", 1) and "Ann" in reasons(p, "a", 2) and "window" in reasons(p, "a", 0)


def test_one_customer_facing_change_a_night_and_no_two_nights_in_a_row():
    # Ann does both, so night 0 and then night 2
    p = make_plan(week([system(), system("web")], [change("a"), change("b", "web")]))
    assert sorted(nights(p).values()) == [0, 2]


def test_internal_system_may_share_a_night_with_another_doer():
    s = [system(nights=[0]), system("vpn", customers=False, skills={"ann": 2, "bob": 2}, nights=[0])]
    p = make_plan(week(s, [change("a"), change("b", "vpn")]))
    assert nights(p) == {"a": 0, "b": 0} and p.changes["b"].doer == "bob"


def test_hours_run_out():
    people = [Person(id="ann", name="Ann", hours=7), Person(id="bob", name="Bob", hours=20)]
    p = make_plan(week([system()], [change("a", due=20), change("b", due=3)], people=people))
    assert nights(p) == {"a": None, "b": 0}          # the one due this week wins
    assert "hours" in p.changes["a"].short


def test_best_set_beats_earliest_deadline_first():
    # one usable night a week each: a (due this week, 100) on night 1 or 3, b (due this week, 100) on night 1 only
    s = [system(nights=[1, 3]), system("web", nights=[1])]
    p = make_plan(week(s, [change("a", due=4), change("b", "web", due=6)]))
    assert nights(p) == {"a": 3, "b": 1}


def test_late_is_better_than_never_but_worse_than_in_time():
    p = make_plan(week([system(nights=[5])], [change("a", due=2)]))
    assert nights(p) == {"a": 5} and p.changes["a"].late == 3 and p.missed == ["a"]


def test_order_between_changes():
    p = make_plan(week([system()], [change("second", due=1, after="first"), change("first", due=20)]))
    n = nights(p)
    assert n["first"] == 0 and n["second"] == 2
    blocked = make_plan(week([system()], [change("second", after="first"), change("first", pin=-1)]))
    assert nights(blocked)["second"] is None and "first" in blocked.changes["second"].short


def test_pinned_against_the_rules_goes_out_and_is_named():
    p = make_plan(week([system()], [change("a", pin=1)], [("bob", "cy")] * 7))
    assert nights(p) == {"a": 1} and p.uncovered == ["a"] and p.changes["a"].undo == []
    assert p.changes["a"].broken


def test_drill_counts_from_wednesday_and_costs_both_four_hours():
    calls = [("bob", "cy")] * 7
    s = system(restore_tested=OLD, runbook_tested=OLD)
    w = week([s], [change("a")], calls, drills=[Drill(system="db", learner="bob", teacher="ann")])
    p = make_plan(w)
    assert nights(p) == {"a": 2} and p.changes["a"].undo == ["bob"]
    # ann: 4 hours drill and 4 hours change, bob: 4 hours drill
    assert {x.id: x.used for x in p.people} == {"ann": 8, "bob": 4, "cy": 0}


def test_a_drill_needs_a_teacher_who_can_do_it():
    w = week([system()], [], drills=[Drill(system="db", learner="cy", teacher="bob")])
    assert make_plan(w).drills[0].problem
    assert nights(make_plan(week([system()], [change("a")], [("cy", "bob")] * 7,
                                 drills=[Drill(system="db", learner="cy", teacher="bob")]))) == {"a": None}


def test_a_change_with_no_open_night_left_before_its_deadline_counts_as_due_this_week():
    # Due next Tuesday (day 8). Open on Tuesday: it can wait. Open on Wednesday only: this week is the last chance.
    late = make_plan(week([system(nights=[2])], [change("a", due=8, pin=-1)]))
    assert late.missed == ["a"] and late.changes["a"].due_this_week
    assert make_plan(week([system(nights=[1])], [change("a", due=8, pin=-1)])).missed == []
    # Two changes for one night: the one that has its last chance goes
    s = [system(nights=[2]), system("web", nights=[1, 2])]
    p = make_plan(week(s, [change("web", "web", due=8), change("db", due=8)], frozen=[1]))
    assert nights(p) == {"web": None, "db": 2} and p.missed == []


def test_two_changes_pinned_on_one_night_both_name_the_rule():
    p = make_plan(week([system(), system("web")], [change("a", pin=1), change("b", "web", pin=1)]))
    assert "already touches customers" in " ".join(p.changes["a"].broken)
    assert "already touches customers" in " ".join(p.changes["b"].broken)
    assert "already works" in " ".join(p.changes["a"].broken)


def test_hours_in_a_reason_are_never_below_zero():
    people = [Person(id="ann", name="Ann", hours=2), Person(id="bob", name="Bob", hours=20)]
    p = make_plan(week([system()], [change("a", pin=1), change("b")], people=people))
    assert "Ann has 0 of the 4 hours" in reasons(p, "b", 4)


def test_a_reason_for_waiting_names_the_night():
    p = make_plan(week([system(nights=[1]), system("web", nights=[1])], [change("a", due=3), change("b", "web")]))
    assert p.changes["b"].short.startswith("Tuesday was closest: \"a\" already")


def test_the_message_names_the_broken_rules():
    w = week([system()], [change("a", pin=1)], [("bob", "cy")] * 7)
    assert "Against the rules: Bob and Cy are on call" in message(w, make_plan(w))


def test_the_other_teacher_is_tried_when_the_first_is_away():
    # Ann has most hours but is away on Monday and Tuesday; Dan can lead the drill
    people = [Person(id="ann", name="Ann", hours=40, off=[0, 1]), Person(id="dan", name="Dan", hours=20),
              Person(id="bob", name="Bob", hours=20), Person(id="cy", name="Cy", hours=20)]
    best = suggest(week([system(skills={"ann": 2, "dan": 2})], [change("a", due=5)], [("bob", "cy")] * 7, people))[0]
    assert (best.kind, best.teacher, best.gains) == ("drill", "dan", ["a"])


def test_single_person_risk():
    p = make_plan(week([system(), system("web", skills={"ann": 2, "bob": 1})], []))
    assert [(r.system, r.person) for r in p.alone] == [("db", "ann")]
    # Nobody on call for db on a night that Ann is not on call
    assert p.cover["db"][0] == ["ann"]


def test_someone_on_leave_cannot_be_on_call():
    people = [Person(id="ann", name="Ann", hours=20, off=[0]), Person(id="bob", name="Bob", hours=20)]
    p = make_plan(week([system(skills={"ann": 2, "bob": 2})], [], people=people))
    assert p.cover["db"][0] == ["bob"] and p.away == [[0, "ann"]]


def test_suggestion_is_the_move_that_lets_most_urgent_work_go():
    calls = [("bob", "cy")] * 7
    s = [system(skills={"ann": 2}), system("web", skills={"ann": 2, "bob": 2})]
    w = week(s, [change("a", due=5), change("b", "web", due=20)], calls)
    best = suggest(w)[0]
    assert best.kind == "drill" and best.system == "db" and best.gains == ["a"]
    assert best.learner in ("bob", "cy") and best.teacher == "ann"


def test_swap_is_found_when_nobody_has_hours_for_a_drill():
    people = [Person(id="ann", name="Ann", hours=4), Person(id="bob", name="Bob", hours=0), Person(id="cy", name="Cy", hours=0)]
    calls = [("bob", "cy")] * 7
    calls[0] = ("ann", "cy")
    w = week([system(nights=[3])], [change("a", due=5)], calls, people)
    best = suggest(w)[0]
    assert best.kind == "swap" and sorted(best.nights) == [0, 3] and best.gains == ["a"]


def test_when_all_goes_the_suggestion_removes_a_single_person_risk():
    out = suggest(week([system()], [change("a")]))
    assert out[0].kind == "drill" and out[0].gains == [] and out[0].system == "db"


@pytest.mark.parametrize("n", [14])
def test_a_full_week_is_planned_in_time(n):
    import time
    people = [Person(id=f"p{i}", name=f"P{i}", hours=40) for i in range(8)]
    s = [system(f"s{i}", skills={p.id: 2 for p in people}, customers=i % 2 == 0) for i in range(8)]
    w = week(s, [change(f"c{i}", f"s{i % 8}", due=i) for i in range(n)], [("p0", "p1")] * 7, people)
    start = time.monotonic()
    p = make_plan(w)
    suggest(w)
    assert time.monotonic() - start < 6
    assert sum(v is not None for v in nights(p).values()) >= 7
