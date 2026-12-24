import json

import pytest

from benchdesk import intake
from benchdesk.sample import SAMPLE

MAIL = """Hi, Fennel Creek Mutual want to add dwelling fire in three states for renewals from June 1.
We need the rating built and 12,000 policies converted. They do not need billing, that stays on their old system.
They would like June on it. Worth about $90k."""


def reader(needs, **kw):
    return lambda system, text: (json.dumps({"customer": "Fennel Creek Mutual", "kind": "expansion",
                                             "date": "2027-06-01", "needs": needs, **kw}), "test model")


def test_word_rules_read_the_request_and_size_it():
    r = intake.read(MAIL, SAMPLE)
    d = r["draft"]
    assert r["source"] == "rules" and "No model" in r["notes"][0]
    # 30 + 3 x 20 = 90 h of rating. 12,000 policies are three lots of 5,000: 40 + 30 = 70 h.
    assert [(p["skill"], p["hours"]) for p in d["packages"]] == [("rating", 90), ("conversion", 70), ("rating", 16)]
    assert (d["customer"], d["due"], d["date_type"], d["value"]) == ("Fennel Creek Mutual", "2027-06-01", "renewal", 90000)
    # June the month is in the text as well; the engineer is named too.
    assert d["requested_owner"] == "June"
    assert any("Assumed 45" in q for q in r["questions"])


def test_month_name_alone_is_not_an_engineer():
    r = intake.read("Fennel Creek Mutual need rating in two states by June 1.", SAMPLE)
    assert r["draft"]["requested_owner"] == ""


def test_model_answer_is_used_but_hours_come_from_code():
    r = intake.read(MAIL, SAMPLE, chat=reader([{"skill": "rating", "quote": "We need the rating built", "hours": 2}]))
    assert r["source"] == "model" and r["label"] == "test model"
    assert r["draft"]["packages"][0]["hours"] == 90
    assert any("mentions conversion" in q for q in r["questions"])


def test_model_claims_the_text_does_not_support_are_dropped():
    r = intake.read(MAIL, SAMPLE, chat=reader([
        {"skill": "rating", "quote": "We need the rating built"},
        {"skill": "portal", "quote": "they want a new agent portal"},
        {"skill": "billing", "quote": "They do not need billing"},
        {"skill": "astrology", "quote": "Hi"}], date="2027-02-01"))
    assert {p["skill"] for p in r["draft"]["packages"]} == {"rating"}
    said = " ".join(r["notes"])
    assert "Dropped portal" in said and "Dropped billing" in said and "astrology" in said and "2027-02-01" in said
    assert r["draft"]["due"] == "2027-06-01"


@pytest.mark.parametrize("answer", ["sorry", "{}", '{"needs": 4}', '{"needs": [{"skill": "portal", "quote": "xyzzy"}]}',
                                    '{"needs": ["rating"]}', "[]"])
def test_a_useless_model_answer_falls_back_to_the_rules(answer):
    r = intake.read(MAIL, SAMPLE, chat=lambda *a: (answer, "m"))
    assert r["source"] == "rules" and len(r["draft"]["packages"]) == 3


def test_a_dead_model_falls_back_to_the_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = intake.read(MAIL, SAMPLE)
    assert r["source"] == "rules" and "did not give a usable answer" in r["notes"][0]


def test_dates():
    def got(t):
        return [d.isoformat() for d, _ in intake.dates_in(t, SAMPLE.start)]
    assert got("by 3 March") == ["2027-03-03"] and got("by Mar 3rd, 2028") == ["2028-03-03"]
    assert got("on 2027-05-01") == ["2027-05-01"] and got("before January 2") == ["2028-01-02"]
    assert got("on 31 February") == []


def test_nothing_recognised_leaves_questions_not_guesses():
    r = intake.read("Could somebody have a look at this please?", SAMPLE)
    assert r["draft"]["packages"] == [] and r["draft"]["due"] is None and len(r["questions"]) >= 2
