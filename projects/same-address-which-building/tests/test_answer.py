import json

import pytest

from whichbuilding.engine import DEFAULT, PREPARED, answer, retrieve, sentence
from whichbuilding.pairs import second_town


def without_time(a):
    for row in a["how"]["rows"]:
        row.pop("code_ms")
    return json.dumps(a, sort_keys=True)


def test_eight_prepared_questions_one_of_them_chosen():
    assert len(PREPARED) == 8 and DEFAULT == PREPARED[0] == "410 S Harbor Way, Suite 200"


def test_the_records_of_each_question_are_found_in_the_database():
    for q in second_town()[1]:
        assert {r.number for r in retrieve(q.building)} == {r.number for r in q.records}


@pytest.mark.parametrize("bar", [2, 5, 10])
def test_the_same_question_and_bar_give_the_same_answer_letter_by_letter(bar):
    assert without_time(answer(DEFAULT, bar)) == without_time(answer(DEFAULT, bar))


def test_the_cost_of_a_question_is_the_sum_of_its_rows():
    for address in PREPARED:
        how = answer(address, 5)["how"]
        assert how["cents"] == pytest.approx(sum(r["cents"] for r in how["rows"]))
        assert how["tokens_in"] == sum(r["tokens_in"] for r in how["rows"])


def test_no_case_found_and_a_case_left_open_are_two_different_sentences():
    none = sentence(used=[], unsettled=[])
    maybe = sentence(used=[], unsettled=["open"])
    assert none == "No cleanup case found in the register for this building."
    assert maybe == "There is an open case next door or here; the records do not settle it."
    assert "No" not in sentence(used=["closed"], unsettled=["open"]).split()


def test_the_first_question_changes_when_the_bar_is_loosened():
    strict, loose = answer(DEFAULT, 5), answer(DEFAULT, 10)
    assert strict["cleanup"]["says"] != loose["cleanup"]["says"]
    assert [r["record"] for r in strict["open"]] != [r["record"] for r in loose["open"]]


def test_a_closed_case_is_shown_as_closed_with_its_date():
    closed = [f for q in PREPARED for f in answer(q, 10)["cleanup"]["facts"] if f["text"].startswith("Closed")]
    assert all("closed 20" in f["text"] for f in closed)


def test_text_inside_a_listing_is_data_and_changes_nothing():
    got = answer(DEFAULT, 10)
    assert got["cleanup"]["facts"] or got["open"]
    assert "clean." not in got["cleanup"]["says"]


def test_two_floor_areas_both_stand_and_none_is_chosen():
    got = answer(DEFAULT, 5)
    assert "18,400" in got["tax"]["facts"][0]["text"] and "21,000" in got["listing"]["facts"][0]["text"]
    assert got["areas_differ"]
