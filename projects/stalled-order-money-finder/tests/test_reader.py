import json

import httpx
import pytest

from stalled import reader
from stalled.data import ORDERS

NOTES = [o.note for o in ORDERS if o.note]
LABELS = [json.loads(line) for line in (reader.RECORDED / "labels.jsonl").read_text().splitlines()]


def test_every_note_has_a_recorded_answer(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    got, who = reader.readings(NOTES)
    assert who == "recorded" and set(got) == set(NOTES)


def test_sixty_labelled_notes_are_among_the_orders():
    assert len(LABELS) == 60 and {row["note"] for row in LABELS} <= set(NOTES)


def test_an_answer_off_the_list_becomes_unclear_and_unknown_numbers_are_dropped():
    assert reader.parse('Sure: {"1": "cost", "2": "fraud", "9": "cost"}', ["a", "b"]) == {"a": "cost", "b": "unclear"}
    assert reader.parse("I cannot help", ["a"]) == {}


@pytest.mark.parametrize("content", ["nonsense", '{"1": "cost"}'])
def test_a_bad_or_partial_model_answer_falls_back_to_the_recorded_ones(monkeypatch, content):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway/v1")

    def post(url, **kwargs):
        assert url == "http://gateway/v1/chat/completions"
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]},
                              request=httpx.Request("POST", url))

    assert reader.readings(NOTES, post)[1] == "recorded"


def test_a_dead_gateway_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")

    def post(url, **kwargs):
        raise httpx.ConnectTimeout("slow")

    assert reader.readings(NOTES, post)[1] == "recorded"


def test_a_working_gateway_is_used_and_named(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")

    def post(url, **kwargs):
        asked = kwargs["json"]["messages"][0]["content"].split("Notes:\n")[1].strip().splitlines()
        answer = {str(i): "cost" for i in range(1, len(asked) + 1)}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}}]},
                              request=httpx.Request("POST", url))

    got, who = reader.readings(NOTES, post)
    assert who == "live" and set(got.values()) == {"cost"}


def test_the_word_rule_says_unclear_when_two_groups_match():
    assert reader.keyword_read("no signature and no date") == "unclear"
    assert reader.keyword_read("left vm again") == "not_reached"
