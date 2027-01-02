"""A quote that exists is not a promise that was made."""

from datetime import date

import pytest

from callprep import checks, dates, pipeline, vtt

FRIDAY = date(2026, 12, 11)


@pytest.mark.parametrize(
    "words, why",
    [
        ("I should call my past clients.", "wish"),
        ("If the Alders sign, I'll order the sign.", "condition"),
        ("My stager will send the photos Friday.", "other_person"),
        ("I already sent the photos.", "done"),
        ("Should I send the photos Friday?", "question"),
        ("I'm not going to send the photos.", "negation"),
    ],
)
def test_each_kind_of_near_promise_is_refused_for_its_own_reason(words, why):
    assert checks.own_words(words)[0] == why


@pytest.mark.parametrize("reply", ["Mm-hm.", "I hear you.", "Sounds good.", "Okay.", "I'll think about it."])
def test_a_nod_is_no_acceptance(reply):
    assert checks.accepts("You should hold an open house in January.", reply)


def test_a_clear_yes_to_the_same_thing_is_acceptance():
    assert checks.accepts("Can you hold an open house in January?", "Yes, I'll hold one on the ninth.") is None


@pytest.mark.parametrize(
    "words, due",
    [
        ("by the eighteenth", date(2026, 12, 18)),
        ("by next Friday", date(2026, 12, 18)),
        ("by Friday", date(2026, 12, 18)),
        ("by January eighth", date(2027, 1, 8)),
        ("by December thirtieth", date(2026, 12, 30)),
        ("the January third open house that same evening", date(2027, 1, 3)),
        ("by the end of the month", date(2026, 12, 31)),
        ("tomorrow", date(2026, 12, 12)),
    ],
)
def test_due_dates_come_from_the_day_of_the_call(words, due):
    assert dates.due(words, FRIDAY)[1] == due


@pytest.mark.parametrize("words", ["two videos a week", "the first thing I do", "by mid January", "I may call"])
def test_no_date_said_means_no_date(words):
    assert dates.due(words, FRIDAY) is None


def test_a_cue_without_a_speaker_is_refused():
    with pytest.raises(ValueError, match="no speaker"):
        vtt.parse("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nI'll call them.\n")


def call(*turns):
    return {"call_id": "c", "date": "2026-12-11", "turns": [
        {"turn_no": n, "start_ms": 0, "speaker": role, "role": role, "text": text}
        for n, (role, text) in enumerate(turns, 1)]}


def read(turns, quote, turn=1, verdict="supported"):
    item = {"call": 1, "turn": turn, "quote": quote, "what": "w", "claim": "c", "kind": "other", "change": "new"}
    return pipeline.run("Sam", [call(*turns)], [item], lambda *_: verdict)


def test_words_that_are_not_in_that_turn_are_left_out_and_marked():
    left = read([("client", "I'll call them.")], "I'll email them.")["left_out"][0]
    assert left["why"] == "not_there" and not left["quote_stands"]


def test_both_code_and_the_second_reading_must_say_yes():
    turns = [("client", "I'll call them Friday.")]
    assert read(turns, turns[0][1])["promises"]
    assert read(turns, turns[0][1], verdict="not_supported")["left_out"]
    asked = read(turns, turns[0][1], verdict="cannot_tell")
    assert asked["ask_her"] and not asked["promises"]


@pytest.mark.parametrize("answer", [None, 5, "x", {"call": "1"}, {"call": 9}, {"call": 1, "turn": "1"}])
def test_a_badly_formed_item_cannot_reach_the_list(answer):
    result = pipeline.run("Sam", [call(("client", "I'll call."))], [answer], lambda *_: "supported")
    assert not result["promises"]
