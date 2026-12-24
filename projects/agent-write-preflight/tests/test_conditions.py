"""Encoded queries: what the tool knows about a record, and the answer it may give."""
import pytest

from preflight.conditions import ANY, Row, evaluate, implies, parse
from preflight.sandbox import js_matches

U = "javascript:gs.getUserID()"
CASES = [
    ("state=6", {"state": "6"}, "yes"),
    ("state=6", {"state": "2"}, "no"),
    ("state=6", {}, "depends"),
    ("state=6^priority=1", {"state": "6"}, "depends"),
    ("state=6^priority=1", {"state": "2"}, "no"),
    ("state=6^ORstate=7", {"state": "7"}, "yes"),
    # ^OR binds tighter than ^: (state 6 or 7) and priority 1
    ("state=6^ORstate=7^priority=1", {"state": "6", "priority": "2"}, "no"),
    ("state=6^ORstate=7^priority=1", {"state": "7", "priority": "1"}, "yes"),
    ("priority=1^state=6^ORstate=7", {"state": "7", "priority": "3"}, "no"),
    # ^NQ starts a new query: everything before it, or everything after it
    ("state=6^priority=1^NQimpact=1", {"state": "2", "priority": "4", "impact": "1"}, "yes"),
    ("state=6^NQpriority=1", {"state": "2", "priority": "3"}, "no"),
    ("state=6^ORstate=7^assignment_groupISNOTEMPTY^NQpriority=1^EQ", {"state": "6"}, "depends"),
    ("state=6^ORstate=7^assignment_groupISNOTEMPTY^NQpriority=1^EQ", {"state": "1", "priority": "1"}, "yes"),
    ("close_notesISEMPTY", {"close_notes": ""}, "yes"),
    ("close_notesISEMPTY", {"close_notes": "done"}, "no"),
    ("close_notesISNOTEMPTY", {"close_notes": ANY}, "depends"),
    ("stateIN6,7", {"state": "7"}, "yes"),
    ("stateNOT IN6,7", {"state": "7"}, "no"),
    ("state!=6", {"state": "2"}, "yes"),
    ("priority<=2", {"priority": "2"}, "yes"),
    ("short_descriptionLIKEprinter", {"short_description": "The Printer is on fire"}, "yes"),
    ("numberSTARTSWITHINC", {"number": "CHG001"}, "no"),
    ("", {}, "yes"),
    ("state=6^ORDERBYnumber", {"state": "6"}, "yes"),
    ("locationDATEPARTxyz", {"location": "x"}, "depends"),
    (f"requested_by={U}", {"requested_by": "u1"}, "depends"),
]


@pytest.mark.parametrize("query,known,answer", CASES)
def test_three_answers(query, known, answer):
    assert evaluate(parse(query), Row(known, default=ANY)) == answer


CHANGES = [
    ("stateCHANGESTO6", {"state": "2"}, {"state": "6"}, "yes"),
    ("stateCHANGESTO6", {"state": "6"}, {"state": "6"}, "no"),
    ("stateCHANGESFROM2", {"state": "2"}, {"state": "6"}, "yes"),
    ("stateCHANGES", {"state": "2"}, {}, "no"),
    ("stateCHANGESTO6", {}, {"state": "6"}, "depends"),
    ("stateCHANGESTO6", {}, {}, "no"),
]


@pytest.mark.parametrize("query,before,sent,answer", CHANGES)
def test_change_operators_compare_the_record_before_and_after(query, before, sent, answer):
    prev = Row(before, default=ANY)
    assert evaluate(parse(query), prev.write(sent), prev) == answer


def test_a_known_user_settles_a_user_condition():
    row = Row({"requested_by": "u1"})
    assert evaluate(parse(f"requested_by={U}"), row, user="u1") == "yes"
    assert evaluate(parse(f"requested_by={U}"), row, user="u2") == "no"


@pytest.mark.parametrize("query,known,answer", [c for c in CASES if "DATEPART" not in c[0]])
def test_the_sandbox_reads_queries_the_same_way(query, known, answer):
    row = {k: v for k, v in known.items() if v is not ANY}
    expected = evaluate(parse(query), Row(row), user="u1")
    assert expected != "depends"
    assert js_matches(query, row, user="u1") == (expected == "yes")


def test_one_condition_covers_another():
    row = Row({"state": "6"}, default=ANY, touched={"state"})
    assert implies(parse("state=6"), parse("state=6^ORstate=7"), row)
    assert implies(parse("state=6^priority=1"), parse("priority=1"), row)
    assert not implies(parse("state=6"), parse("state=6^priority=1"), row)
    assert not implies(parse("state=6"), parse("state=7"), row)
