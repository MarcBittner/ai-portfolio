"""What the code lets the model say. The model may word the answer; it may not change it."""
import json

import pytest

from wordinggate.answer import Settings, ask
from wordinggate.documents import sample_documents
from wordinggate.golden import LF
from wordinggate.model import Unavailable

BEST = Settings("in_force", "section", "person")
QUOTE = "The plan covers up to 20 visits per calendar year for physical and occupational therapy combined."


def said(**reply):
    def chat(system, prompt, visitor):
        return json.dumps(reply), "test model"
    return chat


def go(chat, question="How many physical therapy visits does Member Jane Doe get?"):
    return ask(sample_documents(), LF, "PPO", "2026-05-12", question, BEST, chat=chat)


def test_good_model_answer_is_shown():
    a = go(said(quote=QUOTE, answer="Up to 20 visits a calendar year. Prior authorization is needed after visit 8."))
    assert a["source"] == "model" and "20 visits" in a["answer"]


@pytest.mark.parametrize("quote,answer,why", [
    (QUOTE.replace("20", "40"), "Up to 40 visits. Prior authorization after visit 8.", "quote"),
    (QUOTE, "Up to 30 visits. Prior authorization after visit 8.", "30"),
    (QUOTE, "Up to 20 visits a year.", "left out"),
    (QUOTE, "", "empty"),
    ("", "Up to 20 visits. Prior authorization after visit 8.", "quote"),
])
def test_model_answer_that_strays_is_replaced(quote, answer, why):
    a = go(said(quote=quote, answer=answer))
    assert a["source"] == "rules" and why in a["source_note"] and "20 visits" in a["answer"]


@pytest.mark.parametrize("bad", ["not json", "[]", '{"quote": 3, "answer": null}'])
def test_garbage_from_the_model(bad):
    assert go(lambda *a: (bad, "m"))["source"] == "rules"


def test_model_gone():
    def dead(*a):
        raise Unavailable("no route")
    a = go(dead)
    assert a["source"] == "rules" and "20 visits" in a["answer"] and "did not answer" in a["source_note"]


def test_the_model_never_sees_the_name_and_is_not_asked_when_a_person_takes_over():
    seen = []

    def chat(system, prompt, visitor):
        seen.append(prompt)
        return "{}", "m"
    go(chat)
    assert "Jane" not in seen[0] and "[name]" in seen[0]
    go(chat, "Is LASIK covered?")
    assert len(seen) == 1
