import pytest

from dmemo import ask, gateway
from dmemo.corpus import GUIDED_QUESTIONS

ANSWERS = {0: "$1,010", 1: "120 MW", 2: "$38.50/MWh"}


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
    ok = ask.answer(index, "What is recorded in Book 388 in favor of Prairie Credit Bank?")
    assert ok["verdict"] == "answered" and "Prairie Credit Bank" in ok["answer"] and ok["page"] == 2
    no = ask.answer(index, "What is the wetlands mitigation ratio?")
    assert no["verdict"] == "abstain" and "wetland" in no["reason"]


def test_question_pii_is_redacted(index):
    r = ask.answer(index, "Is 412-55-9087 the landowner?")
    assert "412-55" not in r["question"]


def _fake(reply):
    def chat(system, prompt, visitor="", max_tokens=350, timeout=None):
        return {"text": reply, "tier": "free", "label": "free model"}
    return chat


def test_model_answer_with_real_quote_is_accepted_and_agrees(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"$1,010 per acre","doc":"D3","page":1,"quote":"ground rent is $1,010 per acre per year"}'))
    r = ask.answer(index, GUIDED_QUESTIONS[0], use_model=True)
    assert r["model"]["used"] and r["model_agrees"]
    assert r["model"]["quote"].replace("\n", " ").startswith("ground rent is $1,010")


def test_model_invented_quote_is_rejected(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"$5,000,000","doc":"D6","page":2,"quote":"bond of $5,000,000 shall be posted"}'))
    r = ask.answer(index, GUIDED_QUESTIONS[3], use_model=True)
    assert r["verdict"] == "abstain" and not r["model"]["used"] and "not found verbatim" in r["model"]["why"]


def test_model_citing_superseded_document_is_rejected(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"$925","doc":"D2","page":1,"quote":"ground rent is $925 per acre per year"}'))
    r = ask.answer(index, GUIDED_QUESTIONS[0], use_model=True)
    assert r["answer"] == "$1,010" and "governing document" in r["model"]["why"]


def test_model_number_not_in_quote_is_rejected(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", _fake(
        '{"answer":"150 MW","doc":"D4","page":1,"quote":"maximum capacity of 120 MW"}'))
    r = ask.answer(index, GUIDED_QUESTIONS[1], use_model=True)
    assert not r["model"]["used"] and "not in its quote" in r["model"]["why"]


def test_gateway_failure_is_reported_not_hidden(index, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise gateway.GatewayError("free model allowance used up for now; offline path shown")
    monkeypatch.setattr(gateway, "chat", boom)
    r = ask.answer(index, GUIDED_QUESTIONS[1], use_model=True)
    assert r["verdict"] == "answered" and "allowance" in r["model"]["why"]
