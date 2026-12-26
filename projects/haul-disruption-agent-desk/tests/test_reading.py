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


@pytest.mark.parametrize("text", [
    "T04 not back in service.", "T04 will be released at 15:00.", "T04 can be released after the test, not before.",
    "Ramp C open again at 15:00.", "Ramp C to be opened later.", "T04 back in service once the brakes are bled.",
])
def test_a_release_that_has_not_happened_is_put_to_a_person(text):
    line = Line(1, "13:42", text)
    asset = mentioned(text)[0]
    assert read_by_rules(line) == []
    raw = {"line": 1, "asset": asset, "state": "open" if "Ramp" in asset else "up", "until": None, "quote": text}
    assert check(raw, {1: line})[0] is None
    assert [o["assets"] for o in settle([], {1: line}, {})[1]] == [[asset]]


def test_every_unit_of_a_list_or_a_range_is_seen():
    assert mentioned("T01 and 2 tagged out") == ["T01", "T02"]
    assert mentioned("Trucks 1, 2 and 3 parked up") == ["T01", "T02", "T03"]
    assert mentioned("T1-T3 down, T5 to 7 fine") == ["T01", "T02", "T03", "T05", "T06", "T07"]
    assert mentioned("Ramp B and C closed") == ["Ramp B", "Ramp C"]
    assert mentioned("T04 to S1, 2 hours late") == ["T04", "S1"]
    assert mentioned("Fitter's 2 hours late") == []


@pytest.mark.parametrize("text", ["All trucks stop, lightning.", "Both ramps closed.", "The small loader is down.", "T15 tagged out.", "Crusher blocked."])
def test_trouble_without_a_known_name_is_put_to_a_person(text):
    line = {1: Line(1, "13:42", text)}
    assert [o["assets"] for o in settle([], line, {})[1]] == [[]]
    # There is nothing to take out, so that answer does not close the line.
    assert len(settle([], line, {1: "out"})[1]) == 1
    assert settle([], line, {1: "fine"})[1] == []


@pytest.mark.parametrize("until", ["3:30", "02:00", "99:99", "13:42"])
def test_an_end_that_is_not_later_than_the_line_is_no_end(until):
    line = Line(1, "13:42", f"Ramp C closed until {until}.")
    assert [(f.state, f.until) for f in read_by_rules(line)] == [("closed", None)]
    found, _ = check({"line": 1, "asset": "Ramp C", "state": "closed", "until": until, "quote": "Ramp C closed"}, {1: line})
    assert found.until is None


def test_a_quote_with_the_name_taken_out_still_counts():
    raw = {"line": 1, "asset": "S3", "state": "down", "until": "17:00", "quote": mask(LOG[0][1])}
    assert check(raw, LINES)[0]
    assert "okafor" not in mask("okafor waits")
