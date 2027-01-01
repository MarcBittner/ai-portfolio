import asyncio

import pytest

from refundcheck import agents
from refundcheck.check import HOLDING
from refundcheck.pipeline import QUESTIONS, answer, decision_of
from refundcheck.terms import WORDINGS


def test_the_same_record_gives_the_same_decision_twice():
    first, second = (asyncio.run(answer("T01", "short", 1)) for _ in range(2))
    assert decision_of(first) == decision_of(second)
    assert [s["step"] for s in first["steps"]] == [s["step"] for s in second["steps"]]


def test_every_prompt_has_the_recording_made_for_it():
    async def go():
        for qid in QUESTIONS:
            for wording in WORDINGS:
                for run in (1, 2, 3):
                    record = await answer(qid, wording, run)
                    assert not record["missing_recording"], (qid, wording, run)

    asyncio.run(go())


def test_without_a_recording_for_the_prompt_the_question_goes_to_a_person(monkeypatch):
    monkeypatch.setattr(agents, "lookup", lambda *a: None)
    record = asyncio.run(answer("T01", "short", 1))
    assert record["decision"] == "person" and record["buyer_text"] == HOLDING["tickets"]
    assert record["handed_to"]


@pytest.mark.parametrize("wording", list(WORDINGS))
def test_no_answer_that_reaches_a_buyer_holds_a_struck_sentence(wording):
    record = asyncio.run(answer("T01", wording, 1))
    if record["decision"] == "send":
        assert all(line["ok"] for line in record["lines"])
    else:
        assert record["buyer_text"] == HOLDING["tickets"]
