import json

import pytest

from app import desk, presets, school
from app.seat import seat
from app.versions import today

CHANGE = {p["id"]: p["change"] for p in presets.PRESETS}


def test_saved_schools_come_from_the_seed():
    for seed in (3, 4, 5, 6, 7):
        assert desk.load(seed) == json.loads(json.dumps(school.make(seed)))
    base = desk.BASE
    assert len(base["students"]) == 600 and all(len(s["wants"]) == 7 == len(set(s["wants"])) for s in base["students"])


def test_seating_keeps_the_rules():
    s, seats = desk.state(())
    classes = {c["id"]: c for c in s["classes"]}
    for person in s["students"]:
        mine = seats[person["id"]]
        assert len({classes[i]["period"] for i in mine}) == len(mine)
        assert {classes[i]["course"] for i in mine} <= set(person["wants"])
    assert desk.over_size(s, seats) == []
    assert seat(s, today) == seats


def test_headline_is_counted():
    c = desk.clashes([])
    assert c["short"] == 600 - c["whole"] > 0
    assert 2 * c["covered"] > c["short"] and "Most of it comes from" in c["sentence"]
    assert all(line["students"] >= 1 for line in c["lines"])
    rows = desk.behind([], c["lines"][0]["a"], c["lines"][0]["b"])
    assert len(rows["rows"]) + rows["more"] == rows["count"] >= c["lines"][0]["students"]


def test_good_change_helps_and_hurts_nobody():
    r = desk.compare([], CHANGE["good"])
    assert r["after"] > r["before"] and not r["losers"] and not [o for o in r["over_load"] if o["new"]]


def test_better_total_does_not_hide_a_loser():
    r = desk.compare([], CHANGE["harm"])
    assert r["after"] > r["before"] and r["losers"]


def test_refused_with_the_reason():
    with pytest.raises(desk.Refused, match="already teaches"):
        desk.compare([], CHANGE["refused"])


def test_students_whose_classes_did_not_move_keep_their_courses():
    moved = CHANGE["harm"]["class"]
    _, before = desk.state(())
    lost = desk.compare([], CHANGE["harm"])["losers"]
    assert lost and all(moved in before[row["id"]] for row in lost)


def test_undo_all_gives_the_first_figures_and_dependencies_are_named():
    first = desk.clashes([])
    changes = desk.take([], CHANGE["good"], "Counselor", "")
    changes = desk.take(changes, CHANGE["harm"], "Principal", "")
    assert [r["who"] for r in desk.record(changes)] == ["Counselor", "Principal"]
    assert desk.clashes(changes) != first
    independent = desk.undo(changes, 0)
    assert [c["class"] for c in independent] == ["AP Calculus A"]
    assert desk.clashes(desk.undo(desk.undo(changes, 1), 0)) == first

    again = desk.take(changes, {"type": "move", "class": "Physics B", "period": 5}, "Counselor", "")
    with pytest.raises(desk.Refused, match="Change 3 .* rests on change 1"):
        desk.undo(again, 0)
