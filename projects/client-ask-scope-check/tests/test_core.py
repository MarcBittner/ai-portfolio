import json
from datetime import date

import pytest

from scopecheck import contract as c
from scopecheck import core

EXPECTED = {"export": ("in", "2.6"), "forecast": ("out", "4"), "alerts": ("partly", "4"), "stars": ("out", "3")}


@pytest.mark.parametrize("mail", list(EXPECTED))
def test_each_mail_gets_its_verdict_and_sentence(mail):
    r = core.check(mail)
    assert (r["verdict"], r["quotes"][0]["section"]) == EXPECTED[mail]
    for q in r["quotes"]:
        assert q["quote"] in core.contract_text()


@pytest.mark.parametrize("quote", ["Forecasts of future sales are not included.", "", "included"])
def test_an_answer_without_a_word_for_word_sentence_is_refused(quote):
    raw = json.dumps({"verdict": "out", "quote": quote, "asked_outside": "a forecast"})
    r = core.check("forecast", raw=raw)
    assert r["refused"] and "draft" not in r


def test_a_wrong_second_sentence_refuses_the_whole_answer():
    raw = json.dumps({"verdict": "partly", "quote": c.PAGES[1][1][2][0], "quote_included": "Filters are free of charge forever.",
                      "asked_outside": "alerts"})
    assert core.check("alerts", raw=raw)["refused"]


def test_price_and_date_are_arithmetic():
    r = core.check("forecast", hours=30)
    assert (r["price"], r["days"], r["new_date"]) == (30 * 165, 8, "Wednesday, March 24, 2027")
    assert "$4,950" in r["draft"] and "March 24, 2027" in r["draft"]
    assert core.add_working_days(date(2027, 3, 12), 1) == date(2027, 3, 15)


def test_a_swap_is_offered_only_when_it_is_large_enough():
    short = core.check("forecast", hours=32, take_out=["2.6"])
    assert not short["swap_ok"] and "take out" not in short["draft"]
    enough = core.check("forecast", hours=32, take_out=["2.4", "2.6"])
    assert enough["swap_ok"] and "section 2.6 (Spreadsheet export, 8 hours)" in enough["draft"]


def test_core_parts_cannot_be_taken_out():
    assert core.check("forecast", hours=10, take_out=["2.1", "2.5", "none"])["take_out"] == []


def test_recorded_answers_are_counted():
    assert core.recorded()["total"] == len(core.ANSWERS["answers"]) == 20
