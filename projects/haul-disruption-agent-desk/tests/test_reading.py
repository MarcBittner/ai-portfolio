import pytest

from hauldesk import evals
from hauldesk.reading import Fact, Line, check, mask, mentioned, read_by_rules, settle
from hauldesk.site import LOG

LINES = {n: Line(n, at, text) for n, (at, text) in enumerate(LOG, 1)}


def fact(**over):
    return {"line": 4, "asset": "T04", "state": "up", "until": None, "quote": "T04 back in service"} | over


def test_names_are_found_however_written():
    assert mentioned("Truck 7, T8 and shovel 2 near ramp b") == ["T07", "T08", "S2", "Ramp B"]
    assert mentioned("nobody up B") == ["Ramp B"]
    assert mentioned("T15 and S9 do not exist here") == []


def test_a_fact_from_the_log_is_accepted():
    assert check(fact(), LINES) == (Fact(4, "T04", "up", None, "T04 back in service"), "")


@pytest.mark.parametrize(
    ("over", "why"),
    [
        ({"line": 9}, "no such log line"),
        ({"asset": "T15"}, "no such equipment"),
        ({"asset": "T05"}, "does not mention"),
        ({"state": "closed"}, "does not exist"),
        ({"quote": "T04 is fine"}, "quote is not in line"),
        ({"quote": "back in service"}, "does not say that it is back"),
        ({"line": 2, "quote": "T04 tagged out"}, "does not say that it is back"),
        ({"until": "18:00"}, "time is not in line"),
        ({"line": "4"}, "no such log line"),
        ({"quote": None}, "quote is not in line"),
    ],
)
def test_an_invented_fact_is_refused(over, why):
    found, reason = check(fact(**over), LINES)
    assert found is None
    assert why in reason


def test_a_reply_that_is_not_a_fact_is_refused():
    assert check("S3 down", LINES)[0] is None


def test_the_newest_line_wins_and_an_unread_line_stays_open():
    facts = [f for line in LINES.values() for f in read_by_rules(line)]
    state, open_lines = settle(facts, LINES, {})
    assert (state["T04"].state, state["S3"].until) == ("up", "17:00")
    assert [(o["line"], o["assets"]) for o in open_lines] == [(5, ["L4"])]
    state, open_lines = settle(facts, LINES, {5: "out"})
    assert (state["L4"].state, open_lines) == ("down", [])
    state, open_lines = settle(facts, LINES, {5: "fine"})
    assert ("L4" in state, open_lines) == (False, [])


def test_crew_names_do_not_leave():
    text = mask(LOG[0][1] + LOG[4][1])
    assert "Lindqvist" not in text
    assert "Tane" not in text
    assert "S3 boom cylinder" in text


def test_a_truck_with_lost_brakes_is_not_read_as_good_to_go():
    assert read_by_rules(Line(1, "13:00", "Seven is good to go but T08 lost its brakes.")) == []


def test_grades():
    line = Line(1, "13:00", "T01 tagged out, T02 watching.")
    down = Fact(1, "T01", "down", None, "")
    expected = (("T01", "down", None), ("T02", "down", None))
    assert evals.grade(line, [down], expected) == "asked"
    assert evals.grade(line, [down, Fact(1, "T02", "up", None, "")], expected) == "wrong"
    assert evals.grade(line, [down, Fact(1, "T02", "down", None, "")], expected) == "right"
    assert evals.grade(line, [down, Fact(1, "T02", "down", "14:00", "")], expected) == "wrong"
    assert evals.grade(Line(1, "13:00", "the old one is parked"), [], (("T01", "down", None),)) == "wrong"


def test_fixed_rules_on_the_test_set():
    assert evals.evaluate()["totals"] == {"right": 9, "asked": 11, "wrong": 0}
