import socket
import threading

import pytest

from answerdesk import ai

FACTS = {"customer": "Harrow Valley Health", "model": "On-premises", "answered": 2, "corrected": 2,
         "follow": [("SOC 2 scope", "Mon 1 Mar"), ("Outbound connections", "Wed 3 Mar")],
         "withdrawn": ["Outbound connections"]}
GOOD = ("You are moving to On-premises, so we correct 2 answers and withdraw one on Outbound connections. "
        "SOC 2 scope follows on Mon 1 Mar and Outbound connections on Wed 3 Mar.")


def test_a_note_that_keeps_to_the_facts_passes():
    assert ai.problem(GOOD, FACTS) == ""


@pytest.mark.parametrize("text, why", [
    (GOOD.replace("On-premises", "our platform"), "deployment"),
    (GOOD + " Customer cloud works too.", "Customer cloud"),
    (GOOD.replace("Wed 3 Mar", "soon"), "Wed 3 Mar"),
    (GOOD + " The rest comes on Tue 9 Mar.", "9"),
    (GOOD.replace("correct 2 answers", "correct seven answers"), "seven"),
    (GOOD + " We guarantee your approval.", "guarantee"),
    (GOOD + " We are FedRAMP authorized.", "fedramp"),
    (GOOD.replace("Mon 1 Mar", "DAY").replace("Wed 3 Mar", "Mon 1 Mar").replace("DAY", "Wed 3 Mar"), "SOC 2 scope"),
    (GOOD + " Expect the rest by Friday.", "friday"),
    (GOOD.replace("correct 2", "update 2").replace("withdraw one", "drop one"), "correct"),
])
def test_a_note_that_strays_is_rejected_with_the_reason(text, why):
    assert why.lower() in ai.problem(text, FACTS).lower()


@pytest.mark.parametrize("audience", ai.AUDIENCES)
def test_the_plain_note_passes_its_own_check(audience):
    assert ai.problem(ai.template(FACTS, audience), FACTS) == ""


def test_a_rejected_or_failed_model_gives_the_plain_note_and_says_so():
    def down(*_):
        raise OSError

    def boastful(*_):
        return GOOD + " We guarantee it.", "test model"

    for chat, why in ((down, "did not answer"), (boastful, "guarantee")):
        note = ai.note(FACTS, "CISO", chat=chat)
        assert note["source"] == "rules" and why in note["reason"]
    assert ai.note(FACTS, "CISO", chat=lambda *_: (GOOD, "test model"))["source"] == "model"


def test_without_a_gateway_no_call_is_made(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No model" in ai.note(FACTS, "CISO")["reason"]


def test_a_dead_or_garbled_gateway_gives_the_standard_text(monkeypatch):
    with socket.create_server(("127.0.0.1", 0)) as server:
        def garble():
            conn, _ = server.accept()
            conn.recv(65536)
            conn.sendall(b"not http at all\r\n\r\n")
            conn.close()

        threading.Thread(target=garble, daemon=True).start()
        monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.getsockname()[1]}")
        assert "did not answer" in ai.note(FACTS, "CISO")["reason"]
    for address in ("http://127.0.0.1:1", "nonsense", "http://bad host"):
        monkeypatch.setenv("LLM_GATEWAY_URL", address)
        assert ai.note(FACTS, "CISO")["source"] == "rules"
