"""What the code lets the model say. The model may word the answer; it may not change it."""
import json
import socket
import threading

import pytest

from wordinggate.answer import Settings, ask
from wordinggate.documents import sample_documents
from wordinggate.golden import LF
from wordinggate.model import Unavailable, fault, gateway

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


def reply(answer, quote):
    return json.dumps({"quote": quote, "answer": answer})


def test_dollars_do_not_pass_for_percent():
    row = "Specialist visit, HDHP: 20% after deductible"
    assert "$20" in fault(reply("You pay $20 after the deductible.", row), row, "20% after deductible")[1]
    assert not fault(reply("You pay 20% after the deductible.", row), row, "20% after deductible")[1]


def test_a_comma_after_a_number_does_not_refuse_a_good_answer():
    assert not fault(reply("Up to 20 visits. After visit 8, prior authorization is needed.", QUOTE), QUOTE,
                     "20 visits. Prior authorization is required after visit 8.")[1]


@pytest.mark.parametrize("sent", [b"garbage\r\n\r\n", b"HTTP/1.1 200 OK\r\ncontent-length: 2\r\n\r\n[]"])
def test_a_broken_gateway_counts_as_no_answer(monkeypatch, sent):
    server = socket.create_server(("127.0.0.1", 0))

    def serve():
        c, _ = server.accept()
        c.recv(65536)
        c.sendall(sent)
        c.close()
    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.getsockname()[1]}")
    with pytest.raises(Unavailable):
        gateway("s", "p", "v")
