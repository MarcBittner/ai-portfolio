"""The hard rule: a statement stays only if every one of its boxes holds what it says it read."""
import pytest

from doorproof.check import check, iou
from doorproof.prompt import ELEMENTS

QUESTION = "Is the fire door on level 2 the one the drawings ask for?"
EVIDENCE = ["schedule", "stair_label"]


def box(source, text):
    return next(e["box"] for e in ELEMENTS[source]["elements"] if e["text"] == text)


def proof(source, text, read=None):
    return {"source": source, "box": box(source, text), "read": read or text}


ASKS = {"text": "The schedule asks for 90 MIN on door D201.",
        "proofs": [proof("schedule", "D201 FIRE RATING 90 MIN", "90 MIN"), proof("schedule", "D201")]}
SHOWS = {"text": "The label on the door shows 45 MIN.", "proofs": [proof("stair_label", "RATING 45 MIN")]}


def reply(*statements, verdict="no", missing=""):
    return {"verdict": verdict, "statements": list(statements), "missing": missing}


def only(statement, evidence=EVIDENCE):
    result = check(reply(statement), QUESTION, evidence)
    assert result["verdict"] == "cannot_tell"
    assert result["statements"][0]["ok"] is False
    return result["statements"][0]["reason"]


def test_overlap_is_area_shared_over_area_covered():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1
    assert iou([0, 0, 10, 10], [5, 0, 15, 10]) == pytest.approx(1 / 3)
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0


def test_proved_statements_and_their_verdict_stand():
    result = check(reply(ASKS, SHOWS), QUESTION, EVIDENCE)
    assert result["verdict"] == "no"
    assert [s["ok"] for s in result["statements"]] == [True, True]
    assert result["struck"] == 0


def test_evidence_that_was_taken_away_proves_nothing():
    result = check(reply(ASKS, SHOWS), QUESTION, ["schedule"])
    assert result["verdict"] == "cannot_tell"
    assert [s["ok"] for s in result["statements"]] == [True, False]
    assert "not given" in result["statements"][1]["reason"]
    assert result["missing"]


def test_box_in_the_wrong_place_is_struck():
    wrong = {"text": "The label shows 45 MIN.",
             "proofs": [{"source": "stair_label", "box": [0, 0, 60, 60], "read": "RATING 45 MIN"}]}
    assert "does not say" in only(wrong)


def test_reading_something_the_place_does_not_say_is_struck():
    wrong = {"text": "The label shows 90 MIN.", "proofs": [proof("stair_label", "RATING 45 MIN", "RATING 90 MIN")]}
    assert "does not say" in only(wrong)


def test_number_that_is_not_in_the_boxes_is_struck():
    wrong = {"text": "The label shows 90 MIN.", "proofs": [proof("stair_label", "RATING 45 MIN")]}
    assert "90" in only(wrong)


def test_quantity_borrowed_from_another_statement_is_struck():
    borrowed = {"text": "The label shows 90 MIN.", "proofs": [proof("stair_label", "FIRE DOOR")]}
    result = check(reply(ASKS, borrowed, verdict="yes"), QUESTION, EVIDENCE)
    assert [s["ok"] for s in result["statements"]] == [True, False]
    assert result["verdict"] == "cannot_tell"


def test_door_mark_proved_elsewhere_in_the_answer_may_be_named_again():
    again = {"text": "The label on D201 shows 45 MIN.", "proofs": [proof("stair_label", "RATING 45 MIN")]}
    assert check(reply(ASKS, again), QUESTION, EVIDENCE)["struck"] == 0


@pytest.mark.parametrize("bad", [
    {"text": "The door is wrong.", "proofs": []},
    {"text": "The door is wrong."},
    {"text": "The door is wrong.", "proofs": [{"source": "schedule", "box": [1, 2], "read": "90 MIN"}]},
    {"text": "The door is wrong.", "proofs": [{"source": "schedule", "box": ["a", 1, 2, 3], "read": "90 MIN"}]},
    {"text": "The door is wrong.", "proofs": ["schedule"]},
])
def test_statement_without_a_usable_proof_is_struck(bad):
    only(bad)


def test_drawn_things_are_read_by_their_exact_name():
    seen = {"text": "The stair door has a closer.", "proofs": [proof("stair_door", "door closer")]}
    assert check(reply(seen, verdict="yes"), QUESTION, ["stair_door"])["struck"] == 0
    seen["proofs"] = [proof("stair_door", "door closer", "door")]
    only(seen, ["stair_door"])


@pytest.mark.parametrize("junk", [{}, {"verdict": "maybe", "statements": "x"}, {"verdict": "yes", "statements": [3]},
                                  [], None])
def test_junk_from_a_model_is_not_an_answer(junk):
    assert check(junk, QUESTION, EVIDENCE)["verdict"] == "cannot_tell"


def test_yes_with_no_statement_is_not_an_answer():
    assert check(reply(verdict="yes"), QUESTION, EVIDENCE)["verdict"] == "cannot_tell"


@pytest.mark.parametrize("heading,cell", [("CLOSER", [579, 111, 677, 175]), ("VISION PANEL", [823, 111, 971, 175])])
def test_a_box_round_a_whole_column_heading_is_that_heading(heading, cell):
    head = {"text": "The schedule has this column.", "proofs": [{"source": "schedule", "box": cell, "read": heading}]}
    assert check(reply(head, verdict="yes"), QUESTION, ["schedule"])["struck"] == 0


def test_a_missing_door_mark_is_named_as_the_mark():
    unnamed = {"text": "Door D202 asks for 90 MIN.", "proofs": [proof("stair_label", "FIRE DOOR")]}
    result = check(reply(unnamed), "Is it right?", EVIDENCE)
    assert "D202" not in result["statements"][0]["reason"]  # the quantity comes first
    unnamed["text"] = "Door D202 is a fire door."
    assert "D202" in check(reply(unnamed), "Is it right?", EVIDENCE)["statements"][0]["reason"]


def test_a_struck_sentence_says_what_is_missing_in_plain_words():
    result = check(reply({"text": "It is rated 90 MIN.", "proofs": []}, verdict="yes"), QUESTION, EVIDENCE)
    assert result["missing"] == "A proof for every sentence of the model's answer. See the struck one below."
