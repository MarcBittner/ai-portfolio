import pytest
from helpers import TODAY, crew, day, empty, job, run, text

from movedesk.tables import Data, TableError, Workdays


def one(hours, tons, contracted, end=3, **kw):
    t = empty()
    job(t, "A", contracted)
    job(t, "B", 5000, lat=31.0)
    crew(t, "C1", "A", -5, end, hours, tons, **kw)
    return t


def test_finished_but_still_booked():
    # 4 x 1000 tons of 4050 is 98.8 percent, and the engine stood yesterday
    c = run(one([9, 9, 9, 9, 0.2], [1000] * 4 + [0], 4050))[0]["C1"]
    assert (c.code, c.free, c.standing) == ("finished", 0, 1)


def test_tons_done_but_engine_runs_is_not_free():
    c = run(one([9] * 5, [1000] * 5, 4500))[0]["C1"]
    assert (c.code, c.free) == ("past", None)


def test_silent_machine_is_never_called_idle():
    t = one([9] * 5, [1000] * 5, 9000)
    t["readings"] = t["readings"][:-1]  # yesterday's reading is missing
    c = run(t)[0]["C1"]
    assert (c.code, c.standing, c.free) == ("unknown", 0, None)


def test_standing_with_tons_left_asks_for_the_reason():
    t = one([9, 9, 9, 0, 0], [1000] * 3, 9000)
    c = run(t)[0]["C1"]
    assert (c.code, c.standing, c.free) == ("stopped", 2, None)
    t["time_off"].append(f"C1,Crusher operator,{day(-2)},{day(1)}")
    c = run(t)[0]["C1"]
    assert c.code == "no-operator" and "Wed Mar 11" in c.why[-1]


@pytest.mark.parametrize("contracted, end, code, free", [
    (8000, 2, "ok", 3),      # 3000 left at 1000 a day: today, Wed, Thu. Booked until Thu.
    (8000, 1, "late", 3),    # booked until Wed, so one day over
    (8000, 4, "early", 3),   # booked until Mon, two working days too long
    (8000, 3, "ok", 3),      # one day of slack is no news
])
def test_finish_day_from_tons_and_pace(contracted, end, code, free):
    c = run(one([9] * 5, [1000] * 5, contracted, end=end))[0]["C1"]
    assert (c.code, c.free) == (code, free)


def test_an_engine_that_mostly_idles_is_shown_even_on_plan():
    t = one([10] * 5, [1000] * 5, 8000, end=2)
    assert not run(t)[0]["C1"].waits  # the helper logs a quarter of the hours at idle
    t["readings"] = [r.replace(",2.5,", ",6,") for r in t["readings"]]
    c = run(t)[0]["C1"]
    assert (c.code, c.waits, c.verdict) == ("ok", True, "On plan, engine idles 60%")


def test_meter_that_runs_backwards_is_left_out():
    t = one([9] * 5, [1000] * 5, 8000)
    cells = t["readings"][3].split(",")
    t["readings"][3] = ",".join([*cells[:2], "50", *cells[3:]])
    crews, _, data, _ = run(t)
    rows = data.query("SELECT run_hours FROM crew_day ORDER BY date")
    assert [r["run_hours"] for r in rows] == [None, 9, 18, 9, 9]  # the 18 hours span the two days around it
    assert any("backwards" in w for w in crews["C1"].why)


def test_two_crossed_machine_records_are_a_list_error():
    t = empty()
    job(t, "A", 9000)
    job(t, "B", 9000, lat=33.0)
    crew(t, "C1", "A", -5, 3, [9] * 5, [1000] * 5, at=(33.0, -85.0))
    crew(t, "C2", "B", -5, 3, [9] * 5, [1000] * 5, at=(30.0, -85.0))
    crews = run(t)[0]
    assert (crews["C1"].code, crews["C1"].swap) == ("swapped", "C2")
    assert (crews["C2"].code, crews["C2"].swap) == ("swapped", "C1")


def test_machine_at_a_place_nobody_booked():
    c = run(one([9] * 5, [1000] * 5, 9000, at=(35.0, -85.0)))[0]["C1"]
    assert c.code == "elsewhere" and "345 miles" in c.why[0] and c.swap is None  # 5 degrees of latitude x 69.1


def test_workdays_skip_the_weekend():
    wd = Workdays(TODAY)
    assert [wd.day(i).isoformat() for i in (-2, -1, 0, 3, 4)] == [
        "2026-03-06", "2026-03-09", "2026-03-10", "2026-03-13", "2026-03-16"]
    assert all(wd.index(wd.day(i)) == i for i in range(-30, 30))


@pytest.mark.parametrize("table, line, value, says", [
    ("readings", 2, "SC1,2026-3-2,5,0,30,-85", "Write a date like"),
    ("readings", 2, "SC1,2026-03-02,lots,0,30,-85", "must be a number"),
    ("readings", 3, "SC1,2026-03-02,1000.0,0,30.0,-85.0", "repeats line 2"),
    ("calendar", 2, "E1,C1,A,2026-03-10,2026-03-01,1", "ends before it starts"),
    ("calendar", 2, "E1,C1,Z,2026-03-01,2026-03-10,1", "not in the jobs table"),
    ("jobs", 2, "A,x,GA,30,-85,nan,2026-03-01", "must be a number"),
])
def test_bad_lines_are_named(table, line, value, says):
    t = one([9] * 5, [1000] * 5, 9000)
    t[table][line - 1] = value
    with pytest.raises(TableError) as e:
        Data(text(t))
    assert (e.value.table, e.value.line) == (table, line) and says in e.value.message
