import json

import pytest

from decisiondesk import reading

MAIL = """Subject: Acknowledgement letters
We send about 45 acknowledgement letters a week to members who appeal. Each one takes 25 minutes by hand.
With the chat assistant a draft took 4 minutes when I tried it on Dana Whitlock's appeal (member ID HX4471902,
DOB 03/14/1961). Checking the draft against the case takes another 7 minutes. About 1 in 10 needed fixing.
A person always signs the letter."""


def values(out):
    return {f["field"]: f["value"] for f in out["facts"]}


def test_member_details_are_masked_before_anything_reads_them():
    masked, kinds = reading.mask(MAIL)
    for secret in ("Dana", "Whitlock", "HX4471902", "03/14/1961"):
        assert secret not in masked
    assert kinds == ["date of birth", "member number", "name"]


@pytest.mark.parametrize("text", ["SSN 123-45-6789", "call 555-201-3344", "write to a.b@example.com",
                                  "patient Ana Ruiz", "Mr. Osei called", "claim number 88120345"])
def test_other_identifiers(text):
    masked, kinds = reading.mask(text)
    assert kinds and "[" in masked


def test_ordinary_text_is_left_alone():
    text = "We handle 300 invoices a month. Finance Reporting asked for Prior Authorization help on 12/01/2026."
    assert reading.mask(text) == (text, [])


def test_rules_read_the_mail():
    out = reading.read_mail(MAIL, chat=None)
    assert out["reader"] == "rules"
    got = values(out)
    # 45 a week * 52 / 12 = 195
    assert got == {"volume": 195, "minutes_now": 25, "minutes_ai": 4, "minutes_check": 7, "redo_share": 0.1,
                   "data": "phi", "tool": "general", "goes_outside": True, "decides_alone": False}
    assert all(reading.squash(f["quote"]) in reading.squash(out["masked_text"]) for f in out["facts"])


def test_nothing_is_guessed_from_an_empty_or_vague_mail():
    assert reading.read_mail("Can we use AI for market research? It would be great.", chat=None)["facts"] == []
    assert reading.read_mail("Subject: help\n", chat=None)["title"] == "help"


def model(facts, **kw):
    def chat(system, text):
        chat.seen = text
        return json.dumps({"title": "Letters", "department": "Operations", "problem": "Slow", "facts": facts, **kw}), "m"
    return chat


def test_model_never_sees_the_member_and_its_checked_facts_are_used():
    chat = model([{"field": "volume", "value": 45, "unit": "week", "quote": "about 45 acknowledgement letters a week"}])
    out = reading.read_mail(MAIL, chat=chat)
    assert "Whitlock" not in chat.seen and "HX4471902" not in chat.seen
    assert out["reader"] == "model" and values(out)["volume"] == 195


@pytest.mark.parametrize("bad", [
    {"field": "volume", "value": 450, "unit": "week", "quote": "about 45 acknowledgement letters a week"},
    {"field": "volume", "value": 45, "unit": "day", "quote": "about 45 acknowledgement letters a week"},
    {"field": "minutes_now", "value": 25, "unit": "minutes", "quote": "it takes 25 minutes each time"},
    {"field": "minutes_now", "value": 25, "unit": "hours", "quote": "Each one takes 25 minutes by hand"},
    {"field": "build_hours", "value": 10, "unit": "hours", "quote": "Each one takes 25 minutes by hand"},
    {"field": "data", "value": "fine", "quote": "members who appeal"},
    {"field": "minutes_now", "value": "lots", "quote": "Each one takes 25 minutes by hand"},
    {"field": ["volume"], "value": 1, "quote": "a"}, "volume", {"field": "volume"},
])
def test_a_fact_the_mail_does_not_back_up_is_dropped_and_said(bad):
    out = reading.read_mail(MAIL, chat=model([bad]))
    name = bad.get("field") if isinstance(bad, dict) else None
    assert not [f for f in out["facts"] if f["field"] == name and f["by"] == "model"]
    assert out["dropped"]


def test_the_stricter_reading_wins_on_protected_data():
    chat = model([{"field": "data", "value": "none", "quote": "A person always signs the letter"},
                  {"field": "goes_outside", "value": False, "quote": "A person always signs the letter"}])
    out = reading.read_mail(MAIL, chat=chat)
    assert values(out)["data"] == "phi" and values(out)["goes_outside"] is True


@pytest.mark.parametrize("reply", ["not json", "[]", '{"facts": 3}', '{"title": 5, "facts": []}'])
def test_a_broken_model_answer_falls_back_to_the_rules(reply):
    out = reading.read_mail(MAIL, chat=lambda s, t: (reply, "m"))
    assert values(out)["minutes_now"] == 25


def test_a_dead_model_falls_back_and_says_so():
    def dead(system, text):
        raise OSError("refused")
    out = reading.read_mail(MAIL, chat=dead)
    assert out["reader"] == "rules" and "did not answer" in out["label"]


def test_model_text_with_a_member_name_from_nowhere_is_not_shown():
    out = reading.read_mail(MAIL, chat=model([], problem="Patient Ana Ruiz waits 90 days"))
    assert "Ruiz" not in out["problem"]


@pytest.mark.parametrize("text, secrets", [
    ("I tried it on Dana Whitlock’s appeal.", ["Dana", "Whitlock"]),
    ("Dana Whitlock's appeal. Dana Whitlock called. Whitlock was upset, Dana cried.", ["Dana", "Whitlock"]),
    ("member Dana Whitlock, born March 14, 1961", ["Whitlock", "March", "1961"]),
    ("Member: Dana R. Whitlock", ["Dana", "Whitlock"]),
    ("a patient named Dana Whitlock", ["Whitlock"]),
    ("patient John O'Neil", ["John", "Neil"]),
    ("Mr Osei called", ["Osei"]),
    ("DOB: 1961-03-14", ["1961"]), ("DOB:03/14/1961", ["1961"]), ("date of birth is 3/14/61", ["3/14"]),
    ("MRN 4471902", ["4471902"]), ("member no. 4471902", ["4471902"]), ("ID:4471902", ["4471902"]),
    ("it was 447190233 again", ["447190233"]), ("(555)201-3344", ["3344"]),
])
def test_the_ways_people_write_member_details(text, secrets):
    masked, kinds = reading.mask(text)
    assert kinds and not [s for s in secrets if s in masked], masked


def test_team_names_are_not_taken_for_members():
    text = "Member Services Team handles 12,000 calls a month and 250000 claims a year."
    assert reading.mask(text) == (text, [])
