import random
from datetime import date

from test_plan import ago, due_on, week

from fixplan import notes, options, sample
from fixplan.model import Incident, Week
from fixplan.plan import Result, report, solve

E1 = {"id": "e1", "name": "E1", "hours": [40, 40], "access": ["a"]}


def names(w, cid="c0", helps=True):
    return [o["label"] for o in options.find(w, cid)["options"] if o["helps"] is helps]


def test_a_closed_day_is_the_only_thing_in_the_way():
    # due Tuesday, windows on Friday only: opening Monday or Tuesday each saves it
    w = week([due_on(1)], [E1], window_days=[4])
    assert names(w) == ["Open an extra window on Mon 2 Mar", "Open an extra window on Tue 3 Mar"]
    first = options.find(w, "c0")["options"][0]
    assert report(Week(**first["week"]))["changes"][0]["state"] == "planned"
    assert report(Week(**first["week"]))["changes"][0]["day"] == 0


def test_an_extra_window_opens_one_day_not_that_weekday_for_ever():
    w = week([due_on(1)], [E1], window_days=[4])
    after = Week(**options.find(w, "c0")["options"][0]["week"])
    assert [d for d in range(14) if d in after.clients[0].extra_days] == [0]
    assert after.clients[0].window_days == [4]


def test_more_hours_do_not_help_when_the_budget_is_the_limit():
    w = week([due_on(1)], [{**E1, "hours": [1, 1]}], incidents=[{"client": "a", "date": ago(3), "minutes": 40}])
    got = options.find(w, "c0")
    assert names(w) == []
    assert any("more hour" in o["label"] and "budget" in o["effect"] for o in got["options"] if not o["helps"])


def test_the_hours_asked_for_are_the_hours_missing():
    w = week([{**due_on(1), "hours": 6}], [{**E1, "hours": [4, 0]}])
    assert names(w) == ["Give E1 2 more hours in week 1"]


def test_using_the_reserve_saves_a_fix_that_the_reserve_alone_blocks():
    w = week([{**due_on(3), "downtime": 35}], [E1], reserve_pct=20)
    assert names(w) == ["Use the reserve for A"]


def test_the_hours_asked_for_count_the_work_already_planned():
    w = week([{**due_on(1), "hours": 6}, {**due_on(1, "moderate"), "hours": 6, "client": "b"}],
             [{**E1, "hours": [6, 0], "access": ["a", "b"]}])
    o = next(o for o in options.find(w, "c1")["options"] if o["helps"])
    assert o["label"] == "Give E1 6 more hours in week 1" and o["hurts"] == []


def test_two_steps_are_offered_only_when_no_single_step_is_enough():
    w = week([{**due_on(1), "hours": 6}], [{**E1, "hours": [4, 0]}], window_days=[4])
    helps = names(w)
    assert helps and all(" and " in x for x in helps)


def test_notes_name_each_late_fix_and_its_date():
    w = week([due_on(1)], [E1], window_days=[4])
    text = notes.write(w, report(w))[0]["text"]
    assert "c0" in text and "Tue 3 Mar" in text and "Fri 6 Mar" in text


def test_sample_opens_with_dates_at_risk_that_one_step_each_can_save():
    w = sample.week(date(2026, 3, 2))
    r = report(w)
    off = [c["id"] for c in r["changes"] if c["state"] in ("late", "missed")]
    assert r["broken"] == [] and off == ["K1", "K5", "K6"]
    assert all(any(o["helps"] for o in options.find(w, cid)["options"]) for cid in off)


def test_sample_reads_the_same_in_any_week():
    a, b = (report(sample.week(d)) for d in (date(2026, 3, 2), date(2027, 11, 8)))
    assert [(c["id"], c["state"], c["day"]) for c in a["changes"]] == [(c["id"], c["state"], c["day"])
                                                                       for c in b["changes"]]


def test_a_long_search_stops_and_says_so(monkeypatch):
    monkeypatch.setattr(options, "SEARCH_SECONDS", -1)
    assert options.find(week([due_on(1)], [E1], window_days=[4]), "c0") == {"id": "c0", "cut": True, "none": False, "options": []}


def test_the_sample_starts_on_a_monday_that_has_not_passed():
    assert [sample.monday(date(2026, 3, d)).day for d in (2, 3, 8)] == [2, 9, 9]


def test_a_step_the_solver_had_no_time_for_is_not_called_useless(monkeypatch):
    w = week([{**due_on(1), "hours": 6}], [{**E1, "hours": [4, 0]}])
    monkeypatch.setattr(options, "solve", lambda _: Result({}, False))
    got = options.find(w, "c0")
    assert got["cut"] and {o["effect"] for o in got["options"]} == {"the planner ran out of time on it"}


def test_the_search_after_the_guided_path_solves_few_enough_plans(monkeypatch):
    w = sample.week(date(2026, 3, 2))
    w = Week(**options.find(w, "K1")["options"][0]["week"])
    w.incidents.append(Incident(client="grants", date=w.start, minutes=4))
    w.client("grants").reserve_pct = 0
    ran = []
    monkeypatch.setattr(options, "solve", lambda *a: ran.append(1) or solve(*a))
    got = options.find(w, "K5")
    assert not got["cut"] and not any(o["helps"] for o in got["options"])
    assert len(ran) <= 15


def test_the_short_cut_never_hides_a_pair_that_helps(monkeypatch):
    rnd, asked, skipped = random.Random(3), 0, 0
    real = options.hopeless
    for _ in range(40):
        ranks = [rnd.choice(["high", "exploited", "moderate"]) for _ in range(4)]
        rows = [{**due_on(rnd.randint(0, 4), r), "client": rnd.choice("ab"), "downtime": rnd.choice([4, 15, 30]),
                 "hours": rnd.choice([2, 5, 8])} for r in ranks]
        w = week(rows, [{**E1, "hours": [6, 0], "access": ["a", "b"]}], window_days=[2],
                 incidents=[{"client": c, "date": ago(9), "minutes": 12} for c in "ab"])
        for row in report(w)["changes"]:
            if row["state"] not in ("late", "missed"):
                continue
            monkeypatch.setattr(options, "hopeless", real)
            quick = options.find(w, row["id"])
            monkeypatch.setattr(options, "hopeless", lambda *_: False)
            full = options.find(w, row["id"])
            asked, skipped = asked + 1, skipped + quick["none"]
            assert [o["label"] for o in quick["options"]] == [o["label"] for o in full["options"]]
    assert asked > 40 and skipped > 5
