import json

import pytest

from pricefile import email_note
from pricefile.email_note import by_rules, read, verified

TEXT = """Hi, the October list is attached.
Runners now ship two to a carton and the list shows the carton price.
The Marlow and Tessel collections are discontinued, please close them out.
Oriel is back-ordered until December, not discontinued."""
NAMES = ["Marlow", "Tessel", "Oriel", "Aster"]


def test_rules_read_the_email():
    r = by_rules(TEXT, NAMES)
    assert r.ended == ["Marlow", "Tessel"]
    assert r.carton_quote.startswith("Runners now ship")


def test_code_throws_out_claims_the_email_does_not_make():
    said = [
        {"collection": "Marlow", "quote": "The Marlow and Tessel collections are discontinued, please close them out."},
        {"collection": "Oriel", "quote": "Oriel is back-ordered until December, not discontinued."},
        {"collection": "Aster", "quote": "The Aster collection is discontinued."},
        {"collection": "Tessel", "quote": "please close them out"},
        {"collection": "Nowhere", "quote": "Hi, the October list is attached."},
    ]
    good, thrown = verified(said, TEXT, NAMES)
    assert [c.collection for c in good] == ["Marlow"]
    assert len(thrown) == 4


def test_model_answer_is_used_when_it_checks_out(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model")
    reply = json.dumps({"discontinued": [
        {"collection": "Tessel", "quote": "The Marlow and Tessel collections are discontinued, please close them out."},
        {"collection": "Oriel", "quote": "Oriel is back-ordered until December, not discontinued."}],
        "carton_quote": "made up"})
    monkeypatch.setattr(email_note, "ask_model", lambda text, names: (f"```json\n{reply}\n```", "test-model"))
    r = read(TEXT, NAMES)
    assert (r.source, r.ended, len(r.thrown), r.carton_quote) == ("model", ["Tessel"], 1, "")


def test_dead_or_babbling_model_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    r = read(TEXT, NAMES)
    assert r.source == "rules" and r.ended == ["Marlow", "Tessel"] and "did not answer" in r.note
    for junk in ("sure!", "[1,2]", '{"discontinued": 5}', '{"discontinued": ["Marlow"]}'):
        monkeypatch.setattr(email_note, "ask_model", lambda text, names, junk=junk: (junk, "m"))
        assert read(TEXT, NAMES).source == "rules"


def test_no_model_set(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = read(TEXT, NAMES)
    assert r.source == "rules" and "No model" in r.note


@pytest.mark.parametrize("sentence", [
    "Marlow will not be discontinued.",
    "We never discontinued Marlow.",
    "Marlow may be discontinued next year.",
    "Is Marlow discontinued?",
    "Prices on Marlow dropped 5%.",
    "Only the 2' x 3' size of Marlow is discontinued.",
    "Tessel is discontinued, Marlow goes up 4%.",
    "Tessel is discontinued and Marlow is not.",
    "Marlow replaces the discontinued Tessel.",
    "Everything except Marlow is discontinued.",
])
def test_a_sentence_that_does_not_end_marlow_leaves_it_on_sale(sentence):
    assert "Marlow" not in by_rules(sentence, NAMES).ended
    assert not verified([{"collection": "Marlow", "quote": sentence}], sentence, NAMES)[0]


@pytest.mark.parametrize("sentence", [
    "Discontinued: Marlow, Tessel.", "Marlow & Tessel are no longer available.",
    "We dropped from our line both the Marlow and the Tessel collections.",
])
def test_a_plain_list_ends_each_collection_in_it(sentence):
    assert by_rules(sentence, NAMES).ended == ["Marlow", "Tessel"]


def test_a_quote_cut_out_of_a_denial_is_thrown_out():
    text = "It is not true that Marlow is discontinued."
    good, thrown = verified([{"collection": "Marlow", "quote": "Marlow is discontinued"}], text, NAMES)
    assert not good and len(thrown) == 1
