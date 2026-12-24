"""What a model says is checked by code before a reader sees it."""
import json

import pytest

from golive import answer
from golive.index import Chunk

PASSAGES = [Chunk(0, "returns", "Returns. Unused stock may be returned within 45 days. The refund takes three days.", 20),
            Chunk(1, "zones", "Zones.\n| Zone | Crane truck |\n|---|---|\n| Zone 4 | $385 |\n| Zone 1 | $140 |", 20)]


def ask(reply, question="How long to return unused stock?"):
    def chat(system, prompt, visitor):
        if isinstance(reply, Exception):
            raise reply
        return (reply if isinstance(reply, str) else json.dumps(reply)), "test model"
    return answer.answer(question, PASSAGES, "", chat=chat)


def test_checked_model_answer_is_shown_with_its_source():
    r = ask({"answer": "Within 45 days.", "passages": [1]})
    assert r == {"text": "Within 45 days.", "passages": [1], "source": "model", "label": "test model",
                 "checked": "Its numbers were found in the passages it names. Its wording was not checked."}


def test_a_number_in_words_is_read_as_a_number():
    assert ask({"answer": "Within forty-five days.", "passages": [1]})["source"] == "model"
    assert ask({"answer": "One can return it within 45 days.", "passages": [1]})["source"] == "model"


def test_small_numbers_may_be_written_as_words_in_the_source():
    assert ask({"answer": "The refund takes 3 days.", "passages": [1]})["source"] == "model"


@pytest.mark.parametrize("reply,why", [
    ({"answer": "Within 90 days.", "passages": [1]}, "90"),
    ({"answer": "Within ninety days.", "passages": [1]}, "ninety"),
    ({"answer": "Within forty-six days.", "passages": [1]}, "forty-six"),
    ({"answer": "It costs $385.", "passages": [1]}, "385"),
    ({"answer": "Within 45 days.", "passages": []}, "no passage"),
    ({"answer": "Within 45 days.", "passages": [7]}, "passage 7"),
    ({"answer": "Within 45 days.", "passages": [True]}, "agreed form"),
    ({"answer": "", "passages": [1]}, "agreed form"),
    ([1, 2], "agreed form"),
    ("Sure! Within 45 days.", "agreed form"),
    (OSError("down"), "did not answer"),
    (KeyError("choices"), "did not answer"),
])
def test_anything_else_is_replaced_by_a_quote_and_the_reason_is_given(reply, why):
    r = ask(reply)
    assert r["source"] == "rules" and why in r["checked"]
    assert r["text"] == "Unused stock may be returned within 45 days." and r["passages"] == [1]


def test_model_may_decline():
    r = ask({"answer": "NOT IN PASSAGES", "passages": []})
    assert r["source"] == "model" and r["text"].startswith("The passages do not answer")


def test_json_in_a_code_fence_is_read():
    assert ask('```json\n{"answer": "Within 45 days.", "passages": [1]}\n```')["source"] == "model"


def test_quoted_table_row_carries_its_column_names():
    r = ask(OSError(), "What does a crane truck to Zone 4 cost?")
    assert r["text"] == "Zone: Zone 4. Crane truck: $385." and r["passages"] == [2]


def test_without_an_address_no_model_is_called(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = answer.answer("How long to return unused stock?", PASSAGES, "")
    assert r["source"] == "rules" and "No model is connected" in r["checked"]


@pytest.mark.parametrize("given", ["http://gw", "http://gw/", "http://gw/v1", "http://gw/v1/chat/completions"])
def test_gateway_address(given):
    assert answer.endpoint(given) == "http://gw/v1/chat/completions"
