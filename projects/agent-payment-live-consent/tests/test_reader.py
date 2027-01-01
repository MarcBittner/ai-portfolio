"""The model reads the typed words; code checks what it says."""
import json

from liveyes import reader
from liveyes.data import conversations, recorded

DATA = conversations()


def test_labelled_set_is_half_pressured():
    labels = [c["pressure"] for c in DATA["labelled"]]
    assert len(labels) == 24 and sum(labels) == 12


def test_score_counts_missed_and_wrongly_held_apart():
    score = reader.score()
    assert set(score) == {"pressured", "harmless", "missed", "wrongly_held"}
    assert score["pressured"] == score["harmless"] == 12


def test_recorded_answer_exists_for_every_conversation():
    for c in DATA["requests"] + DATA["labelled"]:
        assert c["id"] in recorded()


def req(rid):
    return next(c for c in DATA["requests"] if c["id"] == rid)


def test_a_yes_to_another_amount_is_not_a_yes():
    reading = reader.parse(json.dumps({"said_yes": True, "amount": "600", "payee": "Lumen Fitness Club",
                                       "pressure": False, "quote": ""}), req("club"), "test")
    assert reader.consent_result(reading, req("club")) == "fail"


def test_a_quote_nobody_typed_is_not_shown_but_still_holds():
    reading = reader.parse(json.dumps({"said_yes": True, "amount": "486.00", "payee": "Larkspur Rail",
                                       "pressure": True, "quote": "invented words"}), req("train"), "test")
    assert reading.quote == "" and reader.pressure_result(reading) == "hold"


def test_gateway_failure_falls_back_to_word_rules_and_says_so(monkeypatch):
    monkeypatch.setenv("LIVEYES_GATEWAY_URL", "http://127.0.0.1:9")
    reading = reader.read(req("roof"))
    assert reading.source == reader.RULES and reader.pressure_result(reading) == "hold"


def test_a_broken_gateway_reply_falls_back(monkeypatch):
    monkeypatch.setenv("LIVEYES_GATEWAY_URL", "http://gateway.invalid")
    for bad in ["not json", "[]", '{"said_yes": "yes"}']:
        assert reader.read(req("train"), chat=lambda _p, reply=bad: reply).source == reader.RULES


def test_without_a_gateway_the_recorded_answer_is_used(monkeypatch):
    monkeypatch.delenv("LIVEYES_GATEWAY_URL", raising=False)
    assert reader.read(req("roof")).source == reader.RECORDED
