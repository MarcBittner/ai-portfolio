"""Reading a message into facts. The model proposes, the code compares each value with the sentence it came from."""
import json
from datetime import date

import pytest

from hirerun.letters import read_message
from hirerun.model import Unavailable
from hirerun.sample import CHANGE_MESSAGE

D = date.fromisoformat
TODAY = D("2026-10-15")


def rules(text):
    return read_message(text, TODAY)


def values(r):
    return {f["field"]: f["value"] for f in r["facts"]}


def test_sample_message_by_rules():
    assert values(rules(CHANGE_MESSAGE)) == {"start": "2026-10-19", "laptop": "Mac"}


@pytest.mark.parametrize("text,expected", [
    ("New start date: November 9.", {"start": "2026-11-09"}),
    ("She will start on 9 November 2026.", {"start": "2026-11-09"}),
    ("Start date is 2026-11-09 and the salary is $71,500.", {"start": "2026-11-09", "salary": 71500}),
    ("Base salary: $71.5k", {"salary": 71500}),
    ("He has withdrawn his acceptance.", {"withdrawn": True}),
    ("Start moves to January 4.", {"start": "2027-01-04"}),
    ("Hello, nice weather.", {}),
])
def test_rules(text, expected):
    assert values(rules(text)) == expected


def test_two_start_dates_are_a_question_and_not_a_guess():
    r = rules("The start is November 2 or November 9, tell me which.")
    assert "start" not in values(r) and any("two dates" in q for q in r["questions"])


def test_impossible_date_and_weekend():
    assert "start" not in values(rules("Start date: November 31."))
    assert any("Saturday" in q for q in rules("Start date: November 7.")["questions"])


def test_a_date_that_has_passed():
    assert any("passed" in q for q in rules("Start date: 2026-10-01.")["questions"])


def model(*facts):
    return lambda system, prompt, visitor: (json.dumps({"facts": list(facts)}), "test model")


def ask(text, *facts):
    return read_message(text, TODAY, chat=model(*facts))


def test_model_value_with_its_sentence_is_used():
    text = "Could we push Omar back a week, so November 23 for day one?"
    r = ask(text, {"field": "start", "value": "2026-11-23", "quote": "November 23 for day one"})
    assert values(r) == {"start": "2026-11-23"} and r["source"] == "model"


@pytest.mark.parametrize("fact,why", [
    ({"field": "start", "value": "2026-11-30", "quote": "November 23 for day one"}, "does not say"),
    ({"field": "start", "value": "2026-11-23", "quote": "starts November 23"}, "not in the message"),
    ({"field": "salary", "value": 90000, "quote": "November 23 for day one"}, "does not say"),
    ({"field": "bonus", "value": 1, "quote": "November 23"}, "not a fact"),
])
def test_model_value_that_does_not_match_is_dropped(fact, why):
    r = ask("Could we do November 23 for day one?", fact)
    assert values(r) == {} and any(why in q for q in r["questions"])


def test_model_gone_or_garbled():
    def dead(*a):
        raise Unavailable("x")
    for chat in (dead, lambda *a: ("no json", "m"), lambda *a: ('{"facts": 5}', "m")):
        r = read_message(CHANGE_MESSAGE, TODAY, chat=chat)
        assert r["source"] == "rules" and values(r)["start"] == "2026-10-19" and r["note"]


@pytest.mark.parametrize("text", ["He has not withdrawn.", "She has not declined the offer.", "He won't withdraw.",
                                  "There is no reason to withdraw the offer."])
def test_a_denied_withdrawal_is_no_withdrawal(text):
    assert "withdrawn" not in values(rules(text))
    assert "withdrawn" not in values(ask(text, {"field": "withdrawn", "value": True, "quote": text.rstrip(".")}))


def test_a_withdrawal_and_a_start_date_in_one_sentence_are_a_question():
    r = rules("He is not joining on November 2 but on November 9.")
    assert values(r) == {} and any("withdrawal" in q for q in r["questions"])


def test_values_that_differ_between_two_sentences_are_a_question_and_not_the_last_one():
    text = "Start date: November 23. We agreed that she starts November 30."
    facts = [{"field": "start", "value": "2026-11-23", "quote": "Start date: November 23"},
             {"field": "start", "value": "2026-11-30", "quote": "she starts November 30"}]
    for r in (rules(text), ask(text, *facts)):
        assert "start" not in values(r) and any("Which one counts" in q for q in r["questions"])
    three = rules(text + " Start date: November 23.")
    assert "start" not in values(three)


def test_an_unclear_date_does_not_hide_the_salary_in_the_same_sentence():
    r = rules("Start date November 31 and salary $70,000")
    assert values(r) == {"salary": 70000} and r["questions"]


def test_a_date_in_figures_is_a_question():
    r = rules("Start date: 11/9/2026")
    assert values(r) == {} and any("month as a word" in q for q in r["questions"])


def test_a_short_month_with_a_point():
    assert values(rules("She starts Nov. 9 as agreed.")) == {"start": "2026-11-09"}


@pytest.mark.parametrize("text", ["The pay is $45 an hour.", "Salary: $6,500 per month", "Base salary $6,500/month"])
def test_pay_that_is_not_per_year_is_a_question(text):
    r = rules(text)
    assert values(r) == {} and any("a year" in q for q in r["questions"])
    assert values(ask(text, {"field": "salary", "value": 45 if "45" in text else 6500, "quote": text.rstrip(".")})) == {}
