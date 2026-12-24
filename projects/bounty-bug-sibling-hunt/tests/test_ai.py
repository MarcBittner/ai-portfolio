"""The model may propose changes to the rule; the attacks decide whether they are used."""
import json

import pytest

from siblinghunt import ai
from siblinghunt.desk import Desk

GOOD = ["mail.thread", "calendar.event", "files.open", "variables", "helpers", "must_stop", "same_id", "user_identity"]


def reply(ids):
    return lambda system, prompt: json.dumps({"changes": [{"id": i, "why": f"because {i}"} for i in ids]})


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_without_a_model_the_search_answers_and_says_so():
    d = Desk()
    d.widen()
    assert d.widened["source"] == "rules" and set(GOOD) <= d.changes


def test_a_good_proposal_is_used():
    d = Desk()
    d.widen(chat=reply(GOOD))
    assert d.widened["source"] == "model"
    assert d.widened["changes"][0]["why"].startswith("because")


@pytest.mark.parametrize("ids, reason", [
    (GOOD[:-1], "missed extract_table"),
    (GOOD + ["templates.get"], "harmless"),
    (GOOD + ["read_everything"], "unknown"),
])
def test_a_bad_proposal_is_refused_with_the_reason(ids, reason):
    d = Desk()
    d.widen(chat=reply(ids))
    assert d.widened["source"] == "rules" and reason in d.widened["note"]
    assert d.changes == Desk.full_from_search()


@pytest.mark.parametrize("text", ["no json", "[]", '{"changes": [1]}', '{"changes": null}'])
def test_a_garbled_reply_falls_back(text):
    d = Desk()
    d.widen(chat=lambda s, p: text)
    assert d.widened["source"] == "rules"


def test_a_model_that_is_down_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    d = Desk()
    d.widen()
    assert d.widened["source"] == "rules" and "could not be reached" in d.widened["note"]


def test_reply_inside_a_code_fence_is_read():
    assert ai.parse('```json\n{"changes": [{"id": "helpers", "why": "x"}]}\n```') == [{"id": "helpers", "why": "x"}]
