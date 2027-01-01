from datetime import date

import pytest

from callrollout import bench, check, rules

CALL = """Rep: You told me 150 last time.
Buyer: We run 46 trucks. RoadTally, until March 2027.
Rep: Who signs?
Buyer: Dana Whitlock signs. The contract ends in March 2027.
Rep: September 9 for the demo?"""
DAY = date(2026, 9, 1)


def test_rules_read_the_buyer_and_keep_their_source():
    got = rules.read(CALL, DAY)
    assert {f: v for f, (v, _) in got.items()} == {
        "fleet_size": "46", "current_provider": "RoadTally", "contract_end": "2027-03", "next_meeting": "2026-09-09",
        "decision_maker": "Dana Whitlock", "main_need": ""}
    assert got["next_meeting"][1] == "September 9 for the demo?"


def test_rules_stay_silent_when_the_call_gives_two_answers():
    assert rules.fleet_size("Buyer: We had 45 trucks, now 38 trucks.", DAY) == ("", "")
    assert rules.contract_end("Buyer: It ends in May or renews in June.", DAY) == ("", "")
    assert rules.next_meeting("Rep: February 30?", DAY) == ("", "")
    assert rules.read("", DAY) == dict.fromkeys(rules.FIELDS, ("", ""))


def test_a_quote_that_is_not_in_the_call_stops_the_value():
    ok = "We run 46 trucks"
    assert check.problem("fleet_size", "46", ok, CALL, DAY) == ""
    assert "quote" in check.problem("fleet_size", "46", "We run 47 trucks", CALL, DAY)
    assert "quote" in check.problem("fleet_size", "46", "", CALL, DAY)
    # words from two different lines are not a quote
    assert "quote" in check.problem("fleet_size", "46", "last time. We run", CALL, DAY)


@pytest.mark.parametrize("field,value", [
    ("fleet_size", "about 40"), ("fleet_size", "0"), ("current_provider", "Acme"), ("contract_end", "2027-13"),
    ("next_meeting", "2026-02-30"), ("next_meeting", "2026-08-31"), ("next_meeting", "2028-01-01"),
    ("main_need", "price")])
def test_a_value_the_crm_field_cannot_hold_is_stopped(field, value):
    assert check.problem(field, value, "We run 46 trucks", CALL, DAY)


def test_the_labels_are_sound_and_the_rules_make_the_mistakes_we_say():
    calls = bench.calls()
    assert len(calls) == 40
    for c in calls.values():
        for f, v in c["truth"].items():
            assert not v or not check.problem(f, v, None, c["text"], c["date"]), (c["id"], f)
    got = bench.sources()
    # counted by hand from the list of calls: 45 and 300 trucks belong to last year and to a customer
    assert got["rules"]["answers"]["C03"]["fleet_size"]["value"] == "45"
    assert got["rules"]["answers"]["C29"]["fleet_size"]["value"] == "300"
    assert got["rules"]["states"]["fleet_size"].count("W") == 2


def run(body, head="call,field,value,quote"):
    return bench.parse_run(head + "\n" + body)


def test_an_added_run_is_checked_like_any_other():
    got = run("C01,fleet_size,46,We run 46 trucks out of two yards.\n"
              "C02,fleet_size,999,nobody said this\nC03,fleet_size,45,you told me 45 trucks")
    assert got["states"]["fleet_size"][:4] == ["R", "M", "W", "M"]
    assert got["stopped"] == 1 and got["missing"] == 240 - 3


def test_a_run_without_quotes_is_accepted_and_said_so():
    got = run("C01,fleet_size,46", "call,field,value")
    assert got["states"]["fleet_size"][0] == "R" and got["quotes"] is False


@pytest.mark.parametrize("text,part", [
    ("", "empty"), ("a,b\n1,2", "call, field, value"), ("call,field,value\nC99,fleet_size,4", "line 2"),
    ("call,field,value\nC01,colour,red", "line 2"), ("call,field,value\nC01,fleet_size,4\nC01,fleet_size,5", "line 3"),
    ("call,field,value\nC01", "line 2"), ("call,field,value\n", "no answers"),
    ("call,field,value\nC01,fleet_size,\x00", "plain text")])
def test_a_broken_run_names_the_line(text, part):
    with pytest.raises(bench.BadRun, match=part):
        bench.parse_run(text)
