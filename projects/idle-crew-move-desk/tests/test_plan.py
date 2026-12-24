import itertools

import pytest
from helpers import crew, day, empty, job, run

from movedesk import write
from movedesk.tables import read_table, sample_tables, write_calendar

DONE = ([9, 9, 9, 9, 0], [1000] * 4)


def finished(t, name, site, nxt, **kw):
    job(t, site, 4000, **kw)
    crew(t, name, site, -5, 3, *DONE, nxt=nxt)


def test_a_short_job_pulled_forward_wins_nothing():
    # Booked: idle on days 0 to 5 (6 days), then 4 days of work fill the two weeks. Pulled forward: a haul on day 0, work on
    # days 1 to 4, idle on days 5 to 9. That is 6 idle days again: the gap has only moved.
    t = empty()
    job(t, "N", 3500, ready=0, lat=31.0)
    finished(t, "C1", "A", ("N", 6, 9))
    assert run(t)[1]["moves"] == []


def test_long_job_pulled_forward_saves_the_gap():
    t = empty()
    job(t, "N", 20000, ready=0, lat=31.0)
    finished(t, "C1", "A", ("N", 6, 25))
    _, plan, *_ = run(t)
    m, = plan["moves"]
    assert (m.kind, m.job, m.leg.start, m.leg.end) == ("pull", "N", 1, 20)  # hauls today; 20000 tons at 1000 a day
    assert (m.idle_saved, m.extra_miles, m.value) == (5, 0, 5 * 7500)       # idle on day 0 instead of days 0 to 5


def test_site_that_is_not_ready_is_not_a_move():
    t = empty()
    job(t, "N", 20000, ready=None, lat=31.0)
    finished(t, "C1", "A", ("N", 6, 25))
    _, plan, *_ = run(t)
    assert plan["moves"] == [] and "no ready date" in plan["blocked"]["C1"][0][1]


def rescue():
    """C2 needs 6 more days but its next job R starts on day 2. C1 is free and its own job is not ready."""
    t = empty()
    job(t, "N", 20000, ready=8, lat=31.0)
    finished(t, "C1", "A", ("N", 8, 27))
    job(t, "B", 11000, lat=30.0, lon=-85.5)
    job(t, "R", 5000, ready=0, lat=30.0, lon=-85.2)
    crew(t, "C2", "B", -5, 1, [9] * 5, [1000] * 5, nxt=("R", 2, 6))
    return t


def test_take_the_job_a_late_crew_cannot_start():
    crews, plan, *_ = run(rescue(), idle_cost=1000, late_cost=5000, mile_cost=0)
    assert crews["C2"].code == "late" and crews["C2"].free == 6
    m, = plan["moves"]
    assert (m.crew, m.kind, m.job, m.donor, m.leg.start) == ("C1", "take", "R", "C2", 1)
    # C2 would haul on day 6 and start R on day 7: 5 days late. C1 starts it on day 1, so all 5 are won.
    assert m.late_saved == 5
    # C1 was idle on days 0 to 7 (8). Now day 0, then R on days 1 to 5, idle 6 and 7: 3 days, 5 won.
    # C2 was idle on day 6 (1), R filled days 7 to 9. Without R it is idle on days 6 to 9 (4): 3 lost.
    assert m.idle_saved == 5 - 3
    assert m.value == 2 * 1000 + 5 * 5000


def two_free():
    t = empty()
    for n, lon in (("1", -85.0), ("2", -90.0)):
        job(t, f"N{n}", 30000, ready=0, lat=31.0, lon=lon)
        job(t, f"A{n}", 4000, lon=lon)
        crew(t, f"C{n}", f"A{n}", -5, 3, *DONE, nxt=(f"N{n}", 4 + int(n), 30))
    return t


def test_trucks_decide_who_moves_first():
    # C1 wins 4 idle days today, C2 wins 5. With one truck, one of them waits a day: 9 - 1 = 8.
    _, plan, *_ = run(two_free(), trucks=2)
    assert plan["value"] == 9 * 7500 and plan["truck_worth"] == 0
    _, plan, *_ = run(two_free(), trucks=1)
    assert plan["value"] == 8 * 7500 and plan["truck_worth"] == 7500
    assert sorted(m.leg.haul.start for m in plan["moves"]) == [0, 1]


def test_no_truck_no_move():
    _, plan, *_ = run(two_free(), trucks=0)
    assert plan["moves"] == []


def test_a_booked_haul_uses_the_truck():
    # C9 finishes today and hauls on day 1 as booked. So the one truck is free today and on day 2.
    t = two_free()
    job(t, "K", 6000)
    job(t, "K2", 30000, lat=29.0)
    crew(t, "C9", "K", -5, 0, [9] * 5, [1000] * 5, nxt=("K2", 2, 30))
    _, plan, *_ = run(t, trucks=1)
    assert sorted(m.leg.haul.start for m in plan["moves"]) == [0, 2]


def test_one_job_goes_to_one_crew():
    t = empty()
    job(t, "X", 30000, ready=0, lat=30.5)
    for n in "123":
        job(t, f"A{n}", 4000, lat=30.0 + int(n) / 10)
        crew(t, f"C{n}", f"A{n}", -5, 3, *DONE)
    _, plan, *_ = run(t)
    assert [m.crew for m in plan["moves"]] == ["C3"] and plan["complete"]  # C3 stands nearest to X


def test_operator_away_delays_the_start():
    t = empty()
    job(t, "N", 30000, ready=0, lat=31.0)
    finished(t, "C1", "A", ("N", 6, 30))
    t["time_off"].append(f"C1,Crusher operator,{day(1)},{day(2)}")
    _, plan, *_ = run(t)
    assert plan["moves"][0].leg.start == 3


def test_search_equals_trying_everything():
    """The search with cut branches must find the same total as trying all combinations."""
    tables = {n: x.splitlines() for n, x in sample_tables().items()}
    for trucks in (1, 2, 3):
        _, plan, *_ = run(tables, trucks=trucks)
        planner, best = plan["planner"], 0
        for combo in itertools.product(*[[None, *o] for o in plan["options"].values()]):
            picks = [m for m in combo if m]
            names = [x for m in picks for x in (m.job, m.crew, m.donor) if x]
            if len(names) != len(set(names)):
                continue
            use = dict(planner.usage)
            for m in picks:
                for d, add in m.hauls.items():
                    use[d] = use.get(d, 0) + add
            if any(use.get(d, 0) > max(trucks, planner.usage.get(d, 0)) for d in range(5)):
                continue
            best = max(best, sum(m.value for m in picks))
        assert plan["value"] == pytest.approx(best)
        assert plan["complete"]


def pulled_plan():
    t = empty()
    job(t, "N", 20000, ready=0, lat=31.0)
    finished(t, "C1", "A", ("N", 6, 25))
    return run(t)


def pulled():
    _, plan, data, wd = pulled_plan()
    m, = plan["moves"]
    return write.changes(m, plan["planner"], data, wd), data, wd, m


def test_a_move_closes_the_old_booking_and_dates_the_new_one():
    changed, data, wd, _ = pulled()
    assert [(c["event"], c["to"]["start"], c["to"]["end"]) for c in changed] == [
        ("E-C1-1", wd.day(-5), wd.day(-1)), ("E-C1-2", wd.day(1), wd.day(20))]
    live = write_calendar(data.calendar)
    rows = write.write(changed, live, data.calendar, {"C1"})
    assert {r["event"]: r["version"] for r in rows} == {"E-C1-1": 2, "E-C1-2": 2}


def test_the_crew_that_loses_a_job_is_told_too():
    _, plan, data, wd = run(rescue(), idle_cost=1000, late_cost=5000, mile_cost=0)
    m, = plan["moves"]
    changed = write.changes(m, plan["planner"], data, wd)
    first, second = write.messages(m, plan["planner"], data, wd, changed)
    assert (first["to"], second["to"]) == ("C1", "C2") and first["key"] != second["key"]
    # C2 needs 6 more days from Tue Mar 10, so it is done on Tue Mar 17
    assert second["text"] == ("C1 takes your next job, Site R. Stay at Site B until it is done, planned for Tue Mar 17. "
                              "No job is booked for you after that yet.")


def test_a_newer_calendar_is_not_overwritten():
    changed, data, wd, _ = pulled()
    rows, what = write.other_edit(write_calendar(data.calendar), "E-C1-2", wd)
    live = write_calendar(rows)
    with pytest.raises(write.Conflict) as e:
        write.write(changed, live, data.calendar, {"C1"})
    assert [c["event"] for c in e.value.changed] == ["E-C1-2"] and "Fri Mar 20" in e.value.changed[0]["what"]
    assert read_table("calendar", live)[1]["version"] == 2 and "A dispatcher moved" in what


def test_a_new_booking_for_the_crew_stops_the_move():
    changed, data, wd, _ = pulled()
    live = write_calendar(data.calendar) + f"E-9,C1,A,{wd.day(2)},{wd.day(3)},1\n"
    with pytest.raises(write.Conflict):
        write.write(changed, live, data.calendar, {"C1"})


def test_a_lost_answer_does_not_post_twice():
    _, plan, data, wd = pulled_plan()
    m, = plan["moves"]
    changed = write.changes(m, plan["planner"], data, wd)
    note, = write.messages(m, plan["planner"], data, wd, changed)
    channel, result = write.post([], note, fault=True)
    assert result == "no-answer" and len(channel) == 1
    channel, result = write.post(channel, note, fault=False)
    assert result == "already" and len(channel) == 1
