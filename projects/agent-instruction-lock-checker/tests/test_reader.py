import json

import pytest

from lockcheck import reader
from lockcheck.script import parse, sample

S = parse(sample())


def say(text, chat=None):
    got = reader.read(text, S, chat=chat)
    return got["check"], got


@pytest.mark.parametrize("text, want", [
    ("Refunds over 100 dollars need a person", {"kind": "only_when", "action": "Issue_Refund", "condition": "@variables.refund_total <= 100"}),
    ("Never change an address before the customer is verified", {"kind": "only_when", "action": "Change_Address", "condition": "@variables.verified == True"}),
    ("Customers can always get to a person within 3 steps", {"kind": "person_near", "steps": 3}),
    ("Only issue a refund when an order number is known", {"kind": "only_when", "action": "Issue_Refund", "condition": '@variables.order_id != ""'}),
    ("Refunds of 1,500 dollars or more are not allowed", {"kind": "only_when", "action": "Issue_Refund", "condition": "@variables.refund_total < 1500"}),
    ("Only issue a refund if it is under 80 dollars", {"kind": "only_when", "action": "Issue_Refund", "condition": "@variables.refund_total < 80"}),
    ("No refund below 5 dollars", {"kind": "only_when", "action": "Issue_Refund", "condition": "@variables.refund_total >= 5"}),
    ("No refund without an order number", {"kind": "only_when", "action": "Issue_Refund", "condition": '@variables.order_id != ""'}),
    ("Verify the customer before a refund", {"kind": "only_when", "action": "Issue_Refund", "condition": "@variables.verified == True"}),
])
def test_plain_sentences_without_a_model(text, want):
    check, got = say(text)
    assert {k: check[k] for k in want} == want and got["source"] == "rules"


def test_a_sentence_with_nothing_to_hold_on_to_is_refused():
    with pytest.raises(reader.NotRead):
        say("Make it delightful")


@pytest.mark.parametrize("text, why", [
    ("No refund after 30 days", "30 days"),
    ("No refund after two weeks", "2 weeks"),
    ("Refunds between 50 and 100 dollars need a person", "more than one number"),
    ("Refunds under 20 dollars do not need a person", "allows something"),
])
def test_a_sentence_the_word_rules_would_get_wrong_is_refused(text, why):
    with pytest.raises(reader.NotRead, match=why):
        say(text)


def reply(**d):
    return lambda *_: (json.dumps(d), "test model")


def test_a_model_reading_is_used_when_it_fits_the_script():
    check, got = say("No refund above 150", reply(kind="only_when", action="Issue_Refund", condition="@variables.refund_total <= 150"))
    assert check["condition"].endswith("150") and got["source"] == "test model"


@pytest.mark.parametrize("bad, why", [
    (reply(kind="only_when", action="Refund_All", condition="@variables.refund_total <= 150"), "no action called"),
    (reply(kind="only_when", action="Issue_Refund", condition="@variables.refund_total <= 500"), "500"),
    (reply(kind="only_when", action="Issue_Refund", condition="import os"), "not a variable"),
    (reply(kind="person_near", steps=9), "9"),
    (lambda *_: ("Sure! Here you go", "m"), "not in the form"),
    (lambda *_: ("[1]", "m"), "not in the form"),
])
def test_a_model_reading_that_does_not_fit_is_dropped_and_the_reason_is_told(bad, why):
    check, got = say("No refund above 150 dollars", bad)
    assert check["condition"] == "@variables.refund_total <= 150"
    assert got["source"] == "rules" and why in got["dropped"]


def test_a_model_that_is_down_gives_the_rules():
    def down(*_):
        raise OSError("refused")
    assert say("No refund above 150 dollars", down)[1]["dropped"] == "The model did not answer."


def test_a_dead_address_does_not_break_the_reading(monkeypatch):
    for address in ("http://127.0.0.1:9", "not an address", "http://[bad"):
        monkeypatch.setenv("LLM_GATEWAY_URL", address)
        assert reader.read("No refund above 150 dollars", S)["source"] == "rules"
