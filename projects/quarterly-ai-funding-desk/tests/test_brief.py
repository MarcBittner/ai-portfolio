import json
from datetime import date

import httpx
import pytest

from fundingdesk import brief
from fundingdesk.engine import plan
from fundingdesk.model import Inputs
from fundingdesk.sample import sample


@pytest.fixture
def result():
    return plan(Inputs.model_validate(sample(date(2026, 1, 5)).model_dump()), date(2026, 1, 5))


def test_no_model_gives_the_rule_text(result, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    b = brief.write(result)
    assert b["by"] == "rules"
    assert len(b["lines"]) == len(result["asks"])
    assert all(line["by"] == "rules" for line in b["lines"])


def test_dead_address_gives_the_rule_text(result, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    b = brief.write(result)
    assert b["by"] == "rules" and "did not answer" in b["note"]


def answer(result, **changes):
    return {"opening": "The committee is asked to confirm the plan.",
            "lines": {r["id"]: changes.get(r["id"], "The reason is given in the plan.") for r in result["asks"]}}


def test_each_line_is_checked_on_its_own(result):
    fund, hold = (next(r["id"] for r in result["asks"] if r["decision"] == d) for d in ("fund", "hold"))
    reply = answer(result, **{fund: "Returns $77,777,777 a year.", hold: "Approve it."})
    b = brief.write(result, chat=lambda *_: reply)
    by = {x["id"]: x for x in b["lines"]}
    assert by[fund]["by"] == "rules" and "77,777,777" in by[fund]["rejected"]
    assert by[hold]["by"] == "rules" and "approve" in by[hold]["rejected"].lower()
    assert sum(x["by"] == "model" for x in b["lines"]) == len(result["asks"]) - 2
    assert b["by"] == "model"


@pytest.mark.parametrize("text", ["It saves $2.1M.", "It saves two million.", "It saves 40%.", "", "x" * 500])
def test_invented_or_broken_lines_are_refused(text):
    assert brief.problem(text, "Hold it. It stands up at $210,000 a year.", "hold")


def test_numbers_that_are_in_the_facts_pass():
    assert brief.problem("Worth $210,000 a year, so it waits.", "It stands up at $210,000 a year.", "hold") == ""


@pytest.mark.parametrize("reply", [{}, {"lines": []}, {"lines": {"T1": 3}}, [], "text"])
def test_malformed_replies_fall_back(result, reply):
    assert brief.write(result, chat=lambda *_: reply)["by"] == "rules"


def test_gateway_errors_fall_back(result):
    def boom(*_):
        raise httpx.ReadTimeout("slow")
    assert brief.write(result, chat=boom)["by"] == "rules"


def test_the_gateway_is_asked_and_its_answer_is_used(result, monkeypatch):
    sent = {}

    def post(url, **kw):
        sent.update(url=url, **kw)
        text = "Here it is:\n" + json.dumps(answer(result))
        body = {"choices": [{"message": {"content": text}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/")
    monkeypatch.setattr(httpx, "post", post)
    b = brief.write(result)
    assert sent["url"] == "http://gateway.test/v1/chat/completions"
    assert b["by"] == "model" and all(x["by"] == "model" for x in b["lines"])
