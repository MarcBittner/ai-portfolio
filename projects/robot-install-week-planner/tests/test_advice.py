import copy

import pytest

from installweek.advice import advise, levers
from installweek.model import Territory
from installweek.sample import SAMPLE
from installweek.tables import TableError, parse, to_tables


def sample(**edit):
    s = copy.deepcopy(SAMPLE)
    for key, change in edit.items():
        kind, name = key.split("_", 1)
        rows, field = (s["people"], "name") if kind == "p" else (s["jobs"], "id")
        next(r for r in rows if r[field] == name.replace("_", "-")).update(change)
    return Territory(**s)


def row(a, name):
    return next(c for c in a["candidates"] if c["person"] == name)


def test_sample_answer_worked_out_by_hand():
    a = advise(sample())
    assert a["focus"] == "FRE-12" and a["best"] == "Priya"
    # Priya: a day from Tacoma, then 1.5 + 1 + 0.5 handover = 3 days, done Thursday, the day it is due
    b = a["plan"]["bookings"]["FRE-12"]
    assert (b["start"], b["end"], b["days_late"]) == (2, 8, 0)
    # pump cell two days late 6,000 + case packing held six days 10,800 + six trip legs 4,200
    # + two people changed 800 + eight of your hours 800
    assert a["plan"]["cost"] == 2 * 3000 + 6 * 1800 + 6 * 700 + 2 * 400 + 8 * 100
    assert row(a, "Marcus")["why_not"] == "PLC level 1, needs 3"
    assert "32 of your hours" in row(a, "You")["why_not"]
    assert row(a, "Elena")["days_late"] == 1 and row(a, "Elena")["extra"] == 13800
    assert row(a, "Priya")["swaps"] == ["Jo takes TAC-07"]


def test_each_change_is_explained_by_undoing_it():
    a = advise(sample())
    moves = {m["job"]: m for m in a["moves"]}
    assert set(moves) == {"FRE-12", "TAC-07", "PHX-04"}
    assert moves["PHX-04"]["to"] is None and "no date" in moves["PHX-04"]["reason"]
    assert moves["FRE-12"]["reason"].startswith("Marcus cannot finish it: PLC level 1, needs 3")
    keep = moves["TAC-07"]
    assert keep["from"] == "Priya" and keep["to"] == "Jo" and keep["extra"] > 0
    assert "Leaving Priya on it costs" in keep["reason"]


def test_changing_an_input_changes_the_advice():
    a = advise(sample(p_Priya={"off": [1, 2, 3, 4]}))
    assert a["best"] == "Elena"
    jo = advise(sample(p_Jo={"off": [1, 2, 10]}))["plan"]["bookings"]
    assert jo["TAC-07"]["person"] == "Marcus" and jo["TAC-07"]["days_late"] == jo["STO-06"]["days_late"] == 1
    jo_away = advise(sample(p_Jo={"off": [1, 2, 3, 4, 5]}))
    assert jo_away["plan"]["bookings"]["TAC-07"]["person"] != "Jo"
    assert jo_away["plan"]["cost"] > advise(sample())["plan"]["cost"]


def test_choosing_somebody_else_shows_their_plan_and_keeps_the_ranking():
    a = advise(sample(), who="Elena")
    assert a["chosen"] == "Elena" and a["best"] == "Priya"
    assert a["plan"]["bookings"]["FRE-12"]["person"] == "Elena"
    assert a["best_plan"]["bookings"]["FRE-12"]["person"] == "Priya"
    assert a["plan"]["cost"] == row(a, "Elena")["cost"] > row(a, "Priya")["cost"]
    with pytest.raises(ValueError, match="PLC level 1, needs 3"):
        advise(sample(), who="Marcus")


def test_calls_name_the_measured_gap_and_its_worth():
    calls = {c["job"]: c for c in advise(sample())["calls"]}
    air = calls["ONT-03"]
    assert "72 psi" in air["ask"] and "90 psi" in air["ask"]
    assert air["saves"] == 6000                      # two days late at 3,000 a day become none
    assert "17.1 kg" in calls["PHX-04"]["ask"] and "16.2 kg" in calls["PHX-04"]["ask"]


def test_levers_are_ranked_by_what_they_save():
    out = levers(sample())
    assert out["complete"]
    saved = [x["saves"] for x in out["rows"]]
    assert saved == sorted(saved, reverse=True) and all(s > 0 for s in saved)


def test_pins_that_cannot_work_are_reported():
    a = advise(sample(j_TAC_07={"pin": "Tomas"}))     # needs electrical 2, Tomas has 1: coached
    assert a["plan"]["bookings"]["TAC-07"]["coach_hours"] > 0
    bad = advise(sample(j_SAL_02={"pin": "Jo"}))
    assert bad["plan"] is None and "SAL-02" in bad["problem"] and "safety" in bad["problem"].lower()


def test_one_person_team_and_nothing_wrong():
    t = Territory(people=[{"name": "A", "home": "Fresno", "skills": {"mech": 2}}],
                  jobs=[{"id": "x", "site": "x", "city": "Fresno", "work": "w", "due": 3, "late_cost": 10,
                         "booked": "A", "tasks": [{"skill": "mech", "level": 1, "days": 1}]}])
    a = advise(t)
    assert a["best"] == "A" and a["moves"] == [] and a["calls"] == [] and a["plan"]["cost"] == 0


def test_tables_survive_a_round_trip():
    t = sample(j_TAC_07={"pin": "Jo"})
    people, jobs = to_tables(t)
    assert parse(people, jobs, t.policy) == t


@pytest.mark.parametrize("old,new,where", [
    ("plc3:1.5", "plc9:1.5", "Jobs, line 2"),
    ("air 92/90", "steam 92/90", "Jobs, line 2"),
    ("FRE-12,Valley bottler,Fresno", "FRE-12,Valley bottler,Atlantis", "Atlantis"),
    ("site,city", "place,city", "site"),
])
def test_table_faults_say_where(old, new, where):
    people, jobs = to_tables(sample())
    assert old in jobs
    with pytest.raises(TableError, match=where):
        parse(people, jobs.replace(old, new, 1), None)


def test_table_pasted_from_a_spreadsheet():
    people = "name\thome\tplc\nAda\tFresno\t2\n"
    jobs = "id\tsite\tcity\twork\tdue\tlate_cost\ttasks\nX1\tMill\tReno\tCell\tnext Tue\t1,500\tplc2:1\n"
    t = parse(people, jobs, None)
    assert t.jobs[0].due == 7 and t.jobs[0].late_cost == 1500 and t.people[0].skills["plc"] == 2


def note(a, start):
    return next(n["text"] for n in a["notes"] if n["to"].startswith(start))


def test_notes_carry_every_promise_the_plan_makes():
    a = advise(sample(), who="Elena")
    # Elena is one PLC level short for 1.5 days: half as long again is five half days, one hour each
    assert "PLC is one level above you: 5 h with me are set aside" in note(a, "Elena")
    assert "- Coach Elena on FRE-12: PLC, 5 h." in note(a, "You")
    # a customer hears about another engineer also when the job has not started
    assert "- Priya comes instead of Elena, on Thu." in note(a, "Pump housing maker")
    assert "You promised this for Wed. We come after it is done." in note(a, "Pump housing maker")
    assert "We need a date for this before we book the trip." in note(a, "Valve distributor")


def test_a_person_cannot_be_called_like_the_word_for_holding_a_job():
    people, jobs = to_tables(sample())
    with pytest.raises(TableError, match="another name"):
        parse(people.replace("Tomas,", "hold,", 1), jobs.replace(",Tomas,", ",hold,"), None)
