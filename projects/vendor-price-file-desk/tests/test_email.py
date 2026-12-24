import json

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
