import pytest

from vsar import ask, gateway
from vsar.corpus import GUIDED_QUESTIONS

ANSWERS = {0: "$0.40/min", 1: "12 cameras", 2: "30 days"}


@pytest.mark.parametrize("i", [0, 1, 2])
def test_answerable_questions_answer_with_citation(index, i):
    r = ask.answer(index, GUIDED_QUESTIONS[i])
    assert r["verdict"] == "answered" and r["answer"] == ANSWERS[i]
    assert index.docs[r["doc"]].pages[r["page"] - 1].text[r["start"]:r["end"]] == r["quote"]


@pytest.mark.parametrize("i", [3, 4])
def test_unanswerable_questions_abstain(index, i):
    r = ask.answer(index, GUIDED_QUESTIONS[i])
    assert r["verdict"] == "abstain" and "answer" not in r and r["reason"]


def test_free_text_answers_when_covered_and_abstains_when_not(index):
    ok = ask.answer(index, "What does GateKeep charge per monthly active user?")
    assert ok["verdict"] == "answered" and "GateKeep" in ok["answer"]
    no = ask.answer(index, "What is the cloud egress bandwidth cost?")
    assert no["verdict"] == "abstain"


def test_question_pii_is_redacted(index):
    r = ask.answer(index, "Is maria.lopez@example.com the parent?")
    assert "maria.lopez" not in r["question"]


def _fake(reply):
    def chat(system, prompt, visitor="", max_tokens=350, timeout=None):
        return {"text": reply, "tier": "free", "label": "free model"}
    return chat


def test_model_answer_with_real_quote_is_accepted_and_agrees(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"$0.40 per rendered minute","doc":"D2","page":1,"quote":"RenderBox charges $0.40 per rendered minute"}'))
    r = ask.answer(index, GUIDED_QUESTIONS[0], use_model=True)
    assert r["model"]["used"] and r["model_agrees"]


def test_model_invented_quote_is_rejected(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"Yes","doc":"D4","page":2,"quote":"The Definition of Done is attached as Exhibit B"}'))
    r = ask.answer(index, GUIDED_QUESTIONS[3], use_model=True)
    assert r["verdict"] == "abstain" and not r["model"]["used"] and "not found verbatim" in r["model"]["why"]


def test_model_citing_superseded_document_is_rejected(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"26 weeks","doc":"D4","page":1,"quote":"Delivery takes 26 weeks from the start date"}'))
    r = ask.answer(index, "How many weeks is the delivery time?", use_model=True)
    assert r["answer"] == "30 weeks" and "governing document" in r["model"]["why"]


def test_model_number_not_in_quote_is_rejected(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"20 cameras","doc":"D6","page":1,"quote":"Each venue has 12 tripod cameras"}'))
    r = ask.answer(index, GUIDED_QUESTIONS[1], use_model=True)
    assert not r["model"]["used"] and "not in its quote" in r["model"]["why"]


def test_gateway_failure_is_reported_not_hidden(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise gateway.GatewayError("free model allowance used up for now; offline path shown")
    monkeypatch.setattr(gateway, "chat", boom)
    r = ask.answer(index, GUIDED_QUESTIONS[1], use_model=True)
    assert r["verdict"] == "answered" and "allowance" in r["model"]["why"]


def test_model_wrong_doc_id_is_resolved_from_the_retrieved_quote(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"12 cameras","doc":"Edge Device and Network Spec","page":1,"quote":"venue has 12 tripod cameras"}'))
    r = ask.answer(index, GUIDED_QUESTIONS[1], use_model=True)
    assert r["model"]["used"] and r["model"]["doc"] == "D6" and r["model_agrees"]
