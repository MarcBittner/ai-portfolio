"""Weeks small enough to solve on paper. The expected answers were worked out by hand before the solver existed."""
import itertools
import random

from weekdesk.audit import broken_rules
from weekdesk.model import DAYS, Job, Person, Place, Week, Window
from weekdesk.plan import WEIGHT, solve


def person(name="Ann", can=("server",), hours=4, windows=2, **kw):
    return Person(name=name, can=list(can), learning=kw.pop("learning", []), hours=[hours] * 5, windows=windows, **kw)


def job(id, hours=2, skill="server", where="desk", due="Fri", kind="own", **kw):
    return Job(id=id, name=f"Job {id}", system=kw.pop("system", "apps"), hours=hours, skill=skill, where=where, due=due, kind=kind, **kw)


def week(jobs, people, windows=(), reserve=0):
    return Week(jobs=jobs, people=people, windows=list(windows), reserve=reserve)


def missed(w, base=None):
    p = solve(w, base)
    assert broken_rules(w, p.places) == []
    return sorted(p.missed)


TUE = Window(day="Tue", hours=4, systems=["any"])
THU = Window(day="Thu", hours=4, systems=["any"])


def test_two_jobs_that_need_the_same_monday_cannot_both_be_on_time():
    # one person, 4 hours on Monday, two 3-hour jobs due Monday: one of them is late
    w = week([job("a", 3, due="Mon", kind="own"), job("b", 3, due="Mon", kind="directive")], [person()])
    p = solve(w)
    assert p.missed == ["a"]
    assert p.places["b"].block == "Mon"
    assert p.places["a"].block == "Tue"  # late, but still done this week


def test_one_outside_date_outranks_many_of_our_own():
    # Monday has 4 hours: either the 4-hour directive job or four 1-hour jobs of our own
    w = week([job("d", 4, due="Mon", kind="directive")] + [job(f"o{i}", 1, due="Mon") for i in range(4)], [person()])
    assert missed(w) == ["o0", "o1", "o2", "o3"]


def test_no_change_before_the_restore_is_proven():
    # the restore test takes Monday; the only window before the date is Monday evening, which still follows it
    mon = Window(day="Mon", hours=4, systems=["any"])
    w = week([job("r", 4, due="Fri"), job("p", 2, where="window", due="Mon", kind="directive", after=["r"])], [person()], [mon])
    assert missed(w) == []
    # with only 3 free hours a day the 4-hour test fits nowhere, so the patch must not go in either
    w.people[0].hours = [3] * 5
    p = solve(w)
    assert p.missed == ["p", "r"] and p.places == {}


def test_both_halves_of_a_pair_are_never_down_in_one_window():
    a, b = job("a", 1, where="window", due="Tue", apart=["b"]), job("b", 1, where="window", due="Tue")
    assert len(missed(week([a, b], [person(), person("Bo")], [TUE, THU]))) == 1
    b.due = "Thu"
    assert missed(week([a, b], [person(), person("Bo")], [TUE, THU])) == []


def test_a_window_serves_only_its_own_systems():
    j = job("a", 1, where="window", due="Thu", system="network")
    assert missed(week([j], [person()], [Window(day="Tue", hours=4, systems=["apps"])])) == ["a"]
    assert missed(week([j], [person()], [Window(day="Tue", hours=4, systems=["apps", "network"])])) == []


def test_nobody_works_more_windows_than_agreed():
    jobs = [job("a", 4, where="window", due="Tue"), job("b", 4, where="window", due="Thu")]
    assert missed(week(jobs, [person(windows=2)], [TUE, THU])) == []
    assert len(missed(week(jobs, [person(windows=1)], [TUE, THU]))) == 1


def test_hours_held_back_for_incidents_are_not_planned():
    # 5 free hours, 20 percent held back: 4 left, so a 5-hour job does not fit in any day
    w = week([job("a", 5)], [person(hours=5)], reserve=20)
    assert missed(w) == ["a"]
    w.reserve = 0
    assert missed(w) == []


def test_saturday_is_too_late_for_a_friday_date():
    sat = Window(day="Sat", hours=6, systems=["any"])
    p = solve(week([job("a", 2, where="window", due="Fri", kind="audit")], [person()], [sat]))
    assert p.missed == ["a"] and p.places["a"].block == "Sat window"


def test_a_job_stays_where_it_was_when_nothing_forces_it_to_move():
    w = week([job("a", 2), job("b", 2)], [person(), person("Bo")])
    first = solve(w)
    w.jobs.append(job("c", 1, due="later", kind="none"))
    again = solve(w, first.places)
    assert {k: again.places[k] for k in first.places} == first.places


def brute(w):
    """Every way to place every job, checked by the separate rule code. Slow and simple."""
    blocks = list(DAYS[:5]) + [f"{x.day} window" for x in w.windows]
    alone = {j.id: [(p.name, b) for p in w.people for b in blocks
                    if all("runs before" in x for x in broken_rules(w, {j.id: Place(person=p.name, block=b)}))] for j in w.jobs}
    best = None
    for combo in itertools.product(*([None, *alone[j.id]] for j in w.jobs)):
        places = {j.id: Place(person=s[0], block=s[1]) for j, s in zip(w.jobs, combo, strict=True) if s}
        if broken_rules(w, places):
            continue
        cost = sum(WEIGHT[j.kind] for j in w.jobs if j.due != "later"
                   and not (j.id in places and DAYS.index(places[j.id].block[:3]) <= DAYS.index(j.due)))
        best = cost if best is None else min(best, cost)
    return best


def test_the_solver_finds_what_trying_everything_finds():
    r = random.Random(7)
    for _ in range(25):
        jobs = [job(str(i), r.choice([1, 2, 3, 4]), r.choice(["server", "network"]), r.choice(["desk", "window"]),
                    r.choice(["Mon", "Tue", "Wed", "Thu"]),
                    r.choice(["directive", "audit", "own"]), system=r.choice(["apps", "net"])) for i in range(4)]
        if r.random() < .6:
            jobs[1].after = ["0"]
        if r.random() < .6:
            jobs[3].apart = ["2"]
        w = week(jobs, [person(hours=3, windows=1), person("Bo", ["network"], 4)],
                 [Window(day="Tue", hours=3, systems=["any"]), Window(day="Wed", hours=4, systems=["net"])])
        p = solve(w)
        assert broken_rules(w, p.places) == []
        assert p.cost == brute(w)
