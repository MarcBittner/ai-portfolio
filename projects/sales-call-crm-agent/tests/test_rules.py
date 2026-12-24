"""Every expected value here was worked out by hand from the calendar and the call text."""
from datetime import date

import pytest

from callagent import checks, reader, score, text

CALL_DAY = date(2027, 1, 12)  # a Tuesday


def call(*lines, day="2027-01-12"):
    return {"id": "t", "date": day, "lines": [{"side": s, "speaker": s, "text": t} for s, t in lines]}


def proposal(field, value, quote, title=""):
    return {"field": field, "value": value, "quote": quote, "title": title}


@pytest.mark.parametrize("said, expected", [
    ("we sign on March 5", ["2027-03-05"]),
    ("by the 5th of March", ["2027-03-05"]),
    ("on 2027-04-01 at noon", ["2027-04-01"]),
    ("by January 8", ["2028-01-08"]),
    ("by the end of February", ["2027-02-28"]),
    ("by Friday", ["2027-01-15"]),
    ("on Tuesday", ["2027-01-19"]),
    ("by Friday, January 15", ["2027-01-15"]),
    ("tomorrow", ["2027-01-13"]),
    ("in two weeks", ["2027-01-26"]),
    ("February 30", []),
    ("we may 5 of us come", []),
    ("end of the quarter", []),
])
def test_dates(said, expected):
    assert [d.isoformat() for d in text.dates(said, CALL_DAY)] == expected


@pytest.mark.parametrize("said, expected", [
    ("$48,000 for the year", [48000]), ("about 48k", [48000]), ("$1.5 million", [1500000]),
    ("48 thousand dollars", [48000]), ("40 seats", []), ("$12.50", [12.5]),
])
def test_money(said, expected):
    assert text.money(said) == expected


def test_a_quote_that_is_not_in_the_call_is_refused():
    c = call(("customer", "We will sign on February 12."))
    r = checks.check(proposal("close_date", "2027-02-12", "We shall sign on February 12."), c, {})
    assert r["blocked"] and "not in the call" in r["reasons"][0]


def test_a_value_the_quote_contradicts_is_refused():
    c = call(("customer", "We will sign on February 12."))
    r = checks.check(proposal("close_date", "2027-02-21", "We will sign on February 12."), c, {})
    assert r["blocked"] and "February 12, 2027" in r["reasons"][0]


def test_cutting_the_condition_out_of_the_quote_does_not_help():
    c = call(("customer", "If the board agrees we will sign on March 5."))
    r = checks.check(proposal("close_date", "2027-03-05", "we will sign on March 5"), c, {})
    assert not r["blocked"] and any("“If”" in x for x in r["reasons"])


@pytest.mark.parametrize("side, said, field, value, expect", [
    ("rep", "You will sign on March 5.", "close_date", "2027-03-05", "our side"),
    ("customer", "We will not sign on March 5.", "close_date", "2027-03-05", "“not”"),
    ("customer", "We can’t sign on March 5.", "close_date", "2027-03-05", "“can’t”"),
    ("customer", "We sign on Monday, March 5.", "close_date", "2027-03-05", "is a Friday"),
    ("customer", "We sign at the end of the quarter.", "close_date", "2027-03-31", "no exact date"),
    ("customer", "The budget is €48,000.", "amount", "48000", "dollars"),
    ("customer", "The budget is $4,800.", "amount", "4800", "87% below"),
])
def test_what_makes_a_line_unclear(side, said, field, value, expect):
    r = checks.check(proposal(field, value, said), call((side, said)), {"amount": "36000"})
    assert not r["blocked"] and any(expect in x for x in r["reasons"]), r


def test_next_friday_can_mean_two_dates():
    said = "I will send the invoice next Friday."
    r = checks.check(proposal("task", "2027-01-22", said, "send the invoice"), call(("rep", said)), {})
    assert any("two dates" in x for x in r["reasons"])


def test_two_dates_from_the_customer_are_both_shown():
    c = call(("customer", "We will sign on February 12."), ("customer", "No wait, we sign on March 5."))
    r = checks.check(proposal("close_date", "2027-02-12", "We will sign on February 12."), c, {})
    assert r["others"] == ["2027-03-05"] and any("March 5, 2027" in x for x in r["reasons"])


def test_a_task_may_not_say_more_than_the_quote():
    said = "I will send the answers by January 15."
    r = checks.check(proposal("task", "2027-01-15", said, "send the discount"), call(("rep", said)), {})
    assert any("discount" in x for x in r["reasons"])


def test_only_a_person_closes_a_deal():
    r = checks.check(proposal("stage", "Closed won", "We signed today."), call(("customer", "We signed today.")), {})
    assert r["blocked"] and "person" in r["reasons"][0]


@pytest.mark.parametrize("bad", [
    proposal("owner", "x", "We signed today."), proposal("close_date", "soon", "We signed today."),
    proposal("amount", "-5", "We signed today."), proposal("stage", "Won!", "We signed today."),
    proposal("email_permission", "Allowed", "We signed today."), proposal("amount", "nan", "We signed today."),
])
def test_nonsense_values_are_refused(bad):
    assert checks.check(bad, call(("customer", "We signed today.")), {})["blocked"]


def result(reasons=(), blocked=False):
    return {"blocked": blocked, "reasons": list(reasons), "others": []}


def test_a_field_is_saved_alone_only_when_it_earned_it():
    rules = {"min_right": 90, "min_cases": 8}
    ok = {"right": 11, "wrong": 1}
    assert checks.verdict("close_date", result(), ok, rules)[0] == "alone"
    assert checks.verdict("close_date", result(), {"right": 8, "wrong": 1}, rules)[0] == "ask"  # 88.9%
    assert checks.verdict("close_date", result(), {"right": 9, "wrong": 1}, rules)[0] == "alone"  # exactly 90%
    assert checks.verdict("close_date", result(), {"right": 7, "wrong": 0}, rules)[0] == "ask"
    assert checks.verdict("close_date", result(), None, rules)[0] == "ask"
    assert checks.verdict("close_date", result(["unclear"]), ok, rules) == ("ask", ["unclear"])
    assert checks.verdict("amount", result(), {"right": 99, "wrong": 0}, rules)[0] == "ask"
    assert checks.verdict("email_permission", result(), None, rules)[0] == "alone"
    assert checks.verdict("close_date", result(["bad"], True), ok, rules)[0] == "refused"


def test_the_rule_reader_on_the_past_calls():
    """Counted by hand on the 16 calls: 12 clear dates with one wrong, 9 rivals with three wrong, 16 tasks, one wrong."""
    s = score.score([(c, reader.by_rules(c)) for c in score.PAST])
    f = {k: (v["right"], v["wrong"]) for k, v in s["fields"].items()}
    assert f["close_date"] == (11, 1)
    assert f["competitor"] == (6, 3)
    assert f["task"] == (15, 1)
    assert f["amount"] == (3, 1)
    assert s["fields"]["close_date"]["held"] == 3 and s["fields"]["close_date"]["held_wrong"] == 3


def test_worst_case_share_for_a_small_sample():
    # Wilson 95% lower limit for 15 of 16, worked out on paper: 0.717
    assert score.worst_case(15, 1) == 72
    assert score.worst_case(0, 0) == 0


def test_the_model_answer_is_parsed_or_rejected():
    good = '```json\n{"changes":[{"field":"close_date","value":"2027-02-12","quote":"We will sign on February 12."}]}\n```'
    assert reader.parse(good)[0]["value"] == "2027-02-12"
    for bad in ("sorry", "[]", '{"changes": 3}', '{"changes":[{"field":1}]}', ""):
        with pytest.raises(ValueError):
            reader.parse(bad)


def test_addresses_and_phone_numbers_are_masked():
    assert text.mask("Write to owen@harrow.example or +1 (555) 010-7788.") == "Write to [email] or [phone]."
    assert text.mask("We sign on 2027-02-12 for $48,000.") == "We sign on 2027-02-12 for $48,000."
