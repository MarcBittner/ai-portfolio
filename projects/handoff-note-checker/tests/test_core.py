from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from handoffnote import data, evals, loop
from handoffnote.api import app
from handoffnote.claude import claude
from handoffnote.tools import Session, numbers

web = TestClient(app)


def note(call, **kw):
    return web.post("/api/run", json={"transcript": data.BY_ID[call]["text"], **kw}).json()


def test_note_carries_each_figure_with_the_callers_words():
    r = note("buy-1")
    text = data.BY_ID["buy-1"]["text"]
    assert r["facts"] == data.BY_ID["buy-1"]["truth"]
    assert all(f["quote"] in text for f in r["note"]["facts"])
    assert [c["ok"] for c in r["note"]["checks"]] == [True, True]


def test_invented_figure_is_refused_and_retried():
    r = note("buy-1", invent=True)
    refused = [s for s in r["steps"] if s["error"]]
    assert refused[0]["input"]["value"] == 14500
    assert r["facts"]["income"] == 11200


@pytest.mark.parametrize("field,value,quote", [
    ("income", 9000, "We make $11,200 a month."),
    ("income", 11200, "I make $11,200 a month, honest."),
    ("purpose", "reverse", "We want to buy our first home."),
])
def test_unsupported_facts_are_refused(field, value, quote):
    with pytest.raises(ValueError):
        Session(data.BY_ID["buy-1"]["text"]).record_fact(field, value, quote)


def test_agent_words_are_not_the_callers():
    with pytest.raises(ValueError):
        Session("Agent: So you make $9,000.\nCaller: No.").record_fact("income", 9000, "So you make $9,000.")


def test_a_timed_out_tool_is_tried_again():
    r = note("refi-1", timeout=True)
    checks = [s for s in r["steps"] if s["tool"] == "check_program"]
    assert [c["error"] for c in checks] == [True, False]
    assert r["note"]["checks"]


def test_the_loop_stops_when_the_model_never_finishes():
    stuck = {"content": [{"type": "tool_use", "id": "t", "name": "nope", "input": {}}]}
    r = loop.run("Caller: hello", lambda *a: stuck)
    assert len(r["steps"]) == loop.MAX_TURNS and r["note"] is None


def test_gate_finds_the_corrected_figure_and_ships_the_fix():
    r = evals.compare()
    assert r["verdict"] == "SHIP version 2" and r["v2"]["misses"] == []
    assert {(m["call"], m["field"]) for m in r["v1"]["misses"]} == {("buy-2", "Home price or value"), ("refi-2", "Monthly income")}


def test_too_young_is_shown_not_decided():
    r = note("rev-2")
    assert any(c["name"] == "Age" and not c["ok"] for c in r["note"]["checks"])
    assert r["note"]["decision"].startswith("None")


def test_thin_call_lists_what_to_ask():
    assert note("thin-1")["note"]["ask"] == ["Loan amount or balance", "Monthly income", "Monthly debts"]


@pytest.mark.parametrize("text", [
    "Caller: " + "9" * 400,
    "Caller: I make " + "9" * 400 + " a month",
    "Caller: I make $0 a month and the house is worth $0. I want to buy.",
    "no speaker at all",
    "Caller: " + "w" * 3000,
])
def test_odd_input_answers(text):
    assert web.post("/api/run", json={"transcript": text}).status_code == 200


def test_too_long_is_rejected():
    assert web.post("/api/run", json={"transcript": "x" * 4001}).status_code == 422


def test_money_forms():
    assert numbers("about 610k, $1,150, 2 million") == [610000, 1150, 2000000]


def test_claude_adapter_streams_with_cached_system_and_tools():
    seen = {}

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return SimpleNamespace(content=[SimpleNamespace(model_dump=lambda **k: {"type": "text", "text": "ok"})], stop_reason="end_turn")

    client = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: seen.update(kw) or Stream()))
    assert loop.run("Caller: hi", claude(client))["note"] is None
    assert seen["system"][0]["cache_control"] == {"type": "ephemeral"} and seen["tools"][0]["name"] == "record_fact"
