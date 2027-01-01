import json

import httpx
import pytest

from asklaunch import reader
from asklaunch.desk import SAMPLE_ASK


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    for name in ("LLM_GATEWAY_URL", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)


def rules(ask):
    return [(r["outcome"], [w["word"] for w in r["when"]]) for r in reader.by_word_list(ask) if "when" in r]


def test_the_sample_ask():
    assert rules(SAMPLE_ASK) == [
        ("approve", ["Small", "good"]), ("manager", ["Large"]), ("review", ["repeat"]),
        ("account_manager", ["Enterprise"]), ("refuse", ["old"])]
    assert reader.by_word_list(SAMPLE_ASK)[0]["note"] == "Background, no rule."


def test_stated_numbers_are_not_questions_but_the_start_of_an_age_is():
    small, old = reader.by_word_list("Credits under $75 go through. Refuse orders older than 2 months.")
    assert small["when"][0]["options"] == [[["amount", "<", 75]]]
    assert old["when"][0]["options"] == [[["days_since_order", ">", 60]], [["days_since_delivery", ">", 60]]]


def test_two_rules_in_one_sentence_and_everything_else():
    ask = "Small credits go through and large ones need a manager. Everything else gets a review."
    assert rules(ask) == [("approve", ["Small"]), ("manager", ["large"])]
    assert reader.by_word_list(ask)[-1]["rest"] == "review"


@pytest.mark.parametrize("ask", ["Small credits go through unless the account is new.",
                                 "Enterprise accounts should not go through.",
                                 "Nothing over $500 goes through.", "None of the large credits go through.",
                                 "Hardly any large credits go through.", "Stop letting large credits go through.", "Purple credits need a manager."])
def test_a_sentence_it_cannot_read_is_named_and_not_guessed(ask):
    assert reader.by_word_list(ask)[0]["note"].startswith("Not read")
    with pytest.raises(reader.Unreadable, match="Not read"):
        reader.read(ask)


def good_answer():
    return {"rules": [{"quote": "Small credits for good customers should just go through.", "outcome": "approve",
                       "when": [{"word": "Small", "options": [[["amount", "<=", 40]], [["amount", "<=", 80]]]}]}],
            "rest": None}


def model_says(monkeypatch, content, seen=None):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test/v1")
    monkeypatch.setenv("LLM_MODEL", "some-model")
    monkeypatch.setenv("LLM_API_KEY", "k")

    def post(url, json, headers, timeout):
        if seen is not None:
            seen.update(url=url, body=json, headers=headers)
        if isinstance(content, Exception):
            raise content
        return httpx.Response(200, json={"model": "some-model", "choices": [{"message": {"content": content}}]},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(reader.httpx, "post", post)


def test_a_checked_model_reading_is_used_and_unread_sentences_are_named(monkeypatch):
    seen = {}
    model_says(monkeypatch, "```json\n" + json.dumps(good_answer()) + "\n```", seen)
    spec = reader.read(SAMPLE_ASK, "desk")
    assert (spec["by"], spec["reader"]) == ("model", "some-model")
    assert [o["label"] for o in spec["conditions"]["c1"]["options"]] == ["$40 or less", "$80 or less"]
    assert sum(n["note"] == "The model found no rule in this sentence." for n in spec["notes"]) == 5
    assert seen["url"] == "http://model.test/v1/chat/completions"
    assert seen["body"]["model"] == "some-model" and seen["headers"]["authorization"] == "Bearer k"


def broken(**change):
    a = good_answer()
    a["rules"][0] |= change
    return json.dumps(a)


@pytest.mark.parametrize(("content", "why"), [
    (broken(quote="Big customers get everything."), "not in the ask"),
    (broken(outcome="pay_double"), "result that does not exist"),
    (broken(outcome=["approve"]), "result that does not exist"),
    (broken(when=[{"word": "Small", "options": [[["salary", "<=", 4]]]}]), "a request does not have"),
    (broken(when=[{"word": "Small", "options": [[["plan", "==", "gold"]]]}]), "plan cannot be"),
    (broken(when=[{"word": "Small", "options": [[["amount", "<=", "40"]]]}]), "amount cannot be"),
    (broken(when=[{"word": "tiny", "options": [[["amount", "<=", 40]]]}]), "not in the sentence"),
    (broken(when=[]), "no condition"), (broken(when=[3]), "not in the sentence"),
    ('{"rules": [3]}', "agreed form"), ('{"rules": []}', "no sentence"), ("Sure! Here you go", "agreed form"),
    (httpx.ConnectError("down"), "did not answer"), (httpx.ReadTimeout("slow"), "did not answer"),
])
def test_anything_else_from_the_model_falls_back_to_the_word_list(monkeypatch, content, why):
    model_says(monkeypatch, content)
    spec = reader.read(SAMPLE_ASK)
    assert spec["by"] == "word list" and why in spec["why"]
    assert len(spec["rules"]) == 5


def test_a_number_the_sentence_states_must_be_in_the_reading():
    found = [{"quote": "Credits over $500 need a manager.", "outcome": "manager",
              "when": [{"word": "over $500", "options": [[["amount", ">", 5000]]]}]}]
    with pytest.raises(reader.Unreadable, match="leaves out"):
        reader.check("Credits over $500 need a manager.", found)
