"""Expected facts were read from the three sample documents by hand."""
import json

import pytest

from handover import facts
from handover.model import Claim, Doc
from handover.sample import DOCS


def test_the_word_rules_find_each_fact_with_its_words():
    got = {(c.field, c.value, c.doc) for c in facts.by_rules(DOCS)}
    assert got == {
        ("customer", "Larkfield Foods", "order"), ("plan", "Business", "order"), ("seats", 120, "order"),
        ("term_months", 24, "order"), ("annual_value", 57600, "order"), ("start_date", "2027-02-01", "order"),
        ("contact", "Dana Reyes", "call"), ("go_live", "2027-02-22", "call"), ("seats", 150, "mail"),
        ("promise", "import their old folders before go-live", "call"),
        ("promise", "set up single sign-on in week one", "call")}


def test_each_fact_from_the_word_rules_passes_the_check_for_model_facts():
    assert [facts.problem(c, DOCS) for c in facts.by_rules(DOCS)] == [""] * 11


@pytest.mark.parametrize("claim, why", [
    (dict(field="seats", value=200, doc="order", quote="Seats: 200"), "not in the document"),
    (dict(field="seats", value=200, doc="order", quote="Seats: 120"), "do not say 200"),
    (dict(field="go_live", value="2027-03-01", doc="call", quote="go live on 22 February 2027"), "do not say 2027-03-01"),
    (dict(field="seats", value="many", doc="order", quote="Seats: 120"), "not a whole number"),
    (dict(field="seats", value=120, doc="nope", quote="Seats: 120"), "no such document"),
    (dict(field="seats", value=20, doc="order", quote="Seats: 120"), "do not say 20"),
    (dict(field="annual_value", value=57, doc="order", quote="Annual value: $57,600"), "do not say 57"),
])
def test_a_fact_without_proof_is_dropped(claim, why):
    assert why in facts.problem(Claim(**claim), DOCS)


def model(*claims):
    return lambda *_: ("```json\n" + json.dumps({"facts": claims}) + "\n```", "test model")


GOOD = dict(field="seats", value=120, doc="order", quote="Seats: 120")


def test_a_model_keeps_only_its_proven_facts():
    got = facts.read(DOCS, chat=model(GOOD, {**GOOD, "value": 500}, {"field": "colour", "value": "red"}))
    assert [(c.field, c.value) for c in got.claims] == [("seats", 120)]
    assert got.by == "test model" and len(got.dropped) == 2


@pytest.mark.parametrize("chat", [model({**GOOD, "value": 500}), lambda *_: ("no idea", "m"), lambda *_: ("[1, 2]", "m")])
def test_a_useless_answer_gives_the_word_rules(chat):
    got = facts.read(DOCS, chat=chat)
    assert got.by == "rules" and len(got.claims) == 11 and got.dropped


def test_a_dead_address_gives_the_word_rules(monkeypatch):
    for address in ("http://127.0.0.1:9", "nonsense", "http://[bad"):
        monkeypatch.setenv("LLM_GATEWAY_URL", address)
        got = facts.read(DOCS)
        assert got.by == "rules" and got.dropped == ["The model did not answer, so built-in word rules read the documents."]


def test_addresses_and_phone_numbers_do_not_leave_for_the_model():
    seen = []

    def chat(_, prompt, __):
        seen.append(prompt)
        return json.dumps({"facts": [GOOD]}), "m"
    got = facts.read(DOCS, chat=chat)
    assert "larkfield.example" not in seen[0] and "7788" not in seen[0]
    assert "Annual value: $57,600" in seen[0] and got.sent == seen[0]


@pytest.mark.parametrize("text, want", [
    ("1 February 2027", "2027-02-01"), ("Feb 22, 2027", "2027-02-22"), ("2027-02-22", "2027-02-22"),
    ("22nd of February 2027", "2027-02-22"), ("31 February 2027", None), ("soon", None),
])
def test_dates(text, want):
    assert (facts.dates(text) or [None])[0] == want


def test_words_from_other_documents_read_too():
    doc = Doc(id="x", name="x", text="We agreed on 45 users for a 3-year term at $12,500 per year. Go-live is set for March 3, 2027.")
    got = {c.field: c.value for c in facts.by_rules([doc])}
    assert got == {"seats": 45, "term_months": 36, "annual_value": 12500, "go_live": "2027-03-03"}


@pytest.mark.parametrize("text", ["Contact: , unknown", "Customer: .", "Seats: 0", "Annual value: €12,500", "We will not offer a discount."])
def test_word_rules_skip_what_is_empty_or_cannot_be_used(text):
    assert facts.by_rules([Doc(id="x", name="x", text=text)]) == []


def test_another_currency_is_not_taken_as_dollars():
    doc = Doc(id="x", name="x", text="Annual value: €12,500")
    assert "dollars" in facts.problem(Claim(field="annual_value", value=12500, doc="x", quote="Annual value: €12,500"), [doc])


def test_a_number_that_the_model_wrote_as_text_is_still_a_number():
    got = facts.read(DOCS, chat=model({**GOOD, "field": "annual_value", "value": "57,600", "quote": "Annual value: $57,600"}))
    assert [c.value for c in got.claims] == [57600]
