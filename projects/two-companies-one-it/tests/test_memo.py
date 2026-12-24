import json

import pytest
from helpers import MONDAY

from oneit import memo, sample


@pytest.fixture
def ws(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return sample.workspace(MONDAY)


def answer(ws, change=None):
    """A model that repeats the facts, with one item changed."""
    def chat(system, prompt):
        items = [{"n": i["n"], "text": f"{i['system']}: {i['facts']}"[:400]} for i in json.loads(prompt)]
        for n, text in (change or {}).items():
            items[n - 1]["text"] = text
        return "Here you go: " + json.dumps({"items": items}), "test model"
    return memo.write(ws, "executive", chat)


def test_without_a_model_the_rules_write_the_memo(ws):
    m = memo.write(ws, "executive")
    assert m["source"] == "Written by rules (no model)" and len(m["items"]) == 3
    assert "$46,800" in m["items"][1]["heading"]


def test_the_auditor_gets_the_rule_and_the_record(ws):
    text = " ".join(i["text"] for i in memo.write(ws, "auditor")["items"])
    assert "164.504(e)" in text and "Record: contract end 10 March 2026" in text


def test_a_good_answer_is_used(ws):
    m = answer(ws)
    assert m["source"] == "Reasons worded by test model" and not m["rejected"]
    assert {i["by"] for i in m["items"]} == {"model"}


@pytest.mark.parametrize("text, reason", [
    ("Harbor on-site directory would cost $64,800.", "used 64800"),
    ("Harbor on-site directory: decide by 19 January 2026.", "19"),
    ("Harbor on-site directory needs three more weeks.", "used 3"),
    ("The directory would renew.", "did not name the system"),
    ("Harbor on-site directory is fine, so send the notice now.", "argued against"),
    ("Harbor on-site directory was approved.", "approved"),
    ("", "wrote nothing"),
])
def test_a_wrong_reason_is_replaced_by_the_rule(ws, text, reason):
    m = answer(ws, {2: text})
    assert m["items"][1]["by"] == "rules" and "Notice is due by" in m["items"][1]["text"]
    assert reason in m["rejected"][0] and m["items"][0]["by"] == "model"


@pytest.mark.parametrize("reply", ["no json", '{"items": 3}', '{"items": [{"n": 1}]}'])
def test_a_broken_answer_falls_back(ws, reply):
    m = memo.write(ws, "executive", lambda *_: (reply, "m"))
    assert m["source"] == "Written by rules (no model)" and "no usable answer" in m["note"]


def test_a_dead_model_falls_back(ws, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "no usable answer" in memo.write(ws, "executive")["note"]
