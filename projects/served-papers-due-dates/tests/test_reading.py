"""The hard rule: a reading may only report facts, and only facts a paper can prove."""

import json

from duedates import checks, score
from duedates.matter import SAMPLE, work_out

PAPERS = SAMPLE["papers"]
BOOK = {p["id"]: p for p in PAPERS}
IDS = list(BOOK)


def reading():
    from duedates import readings

    return json.loads(readings.recorded("sample")[0])


def lines(answers):
    return {x["event"]: x for x in work_out(PAPERS, [(IDS, answers)])["lines"]}


def test_an_unknown_field_is_retried_once_and_then_goes_to_the_lawyer():
    bad = json.dumps(dict(reading(), advice="trust me"))
    assert checks.read([bad, json.dumps(reading())], BOOK)[1] == 2
    assert {x["status"] for x in lines([bad, bad]).values()} == {"lawyer"}


def test_a_missing_quote_is_rejected():
    facts = reading()
    del facts["dates"][0]["words"]
    assert checks.read([json.dumps(facts)], BOOK)[0] is None


def test_words_that_are_not_in_the_paper_move_nothing():
    facts = reading()
    facts["dates"][1].update(words="Trial will begin on Monday, July 12, 2027.", day="2027-07-12")
    assert "trial" not in lines([json.dumps(facts)])


def test_the_day_of_service_comes_from_the_certificate_and_not_the_heading():
    facts = reading()
    facts["service"][0].update(day="2027-01-12", words="January 12, 2027")
    got = lines([json.dumps(facts)])["admissions_answer"]
    assert got["status"] == "lawyer" and got["day"] is None


def test_a_day_the_words_do_not_give_is_refused():
    facts = reading()
    trial = next(f for f in facts["dates"] if f["event"] == "trial")
    trial["day"] = "2027-07-14"
    assert "trial" not in lines([json.dumps(facts)])


def test_the_28_bundles_to_work_with():
    got = score.score("work")
    assert (got["settled_wrong"], got["held_back"], got["other"]) == (0, 0, 0), got["misses"]


def test_the_planted_mistake_never_counts_against_the_ai():
    assert not any("sample" in miss for miss in score.score()["misses"])
