"""Native tool calling: schema validation, unknown tools, step cap, mocked round-trip."""

import json

import pytest

from agent_sandbox import agent, llm
from agent_sandbox.llm import LLMResult
from agent_sandbox.native import MAX_NATIVE_STEPS
from agent_sandbox.tools import openai_tools, validate_args


def _call(name, args, cid="c1"):
    return {"id": cid, "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}


def _script(monkeypatch, replies):
    seen = []
    it = iter(replies)

    def fake(messages, tools, provider="auto", model=None):
        seen.append([dict(m) for m in messages])
        return next(it), LLMResult("", "openrouter", "m:free", [])

    monkeypatch.setattr(llm, "complete_tools", fake)
    return seen


@pytest.mark.parametrize("name,args,ok", [
    ("calculator", {"expression": "1+1"}, True),
    ("calculator", {}, False),
    ("calculator", {"expression": 5}, False),
    ("calculator", {"expression": "1", "extra": 1}, False),
    ("convert", {"value": "3", "from_unit": "km", "to_unit": "m"}, False),
    ("convert", {"value": True, "from_unit": "km", "to_unit": "m"}, False),
    ("convert", {"value": 3, "from_unit": "km", "to_unit": "m"}, True),
    ("nope", {}, False),
])
def test_validate_args(name, args, ok):
    assert (validate_args(name, args) is None) is ok


def test_validate_args_rejects_non_object():
    assert validate_args("calculator", ["x"]) is not None


def test_openai_tools_shape():
    tools = openai_tools()
    assert {t["function"]["name"] for t in tools} == {
        "calculator", "convert", "date_diff", "search"}
    assert all(t["type"] == "function" and t["function"]["parameters"]["required"]
               for t in tools)


def test_native_round_trip(monkeypatch):
    seen = _script(monkeypatch, [
        {"content": "", "tool_calls": [_call("calculator", {"expression": "6*7"})]},
        {"content": "The answer is 42.", "tool_calls": None},
    ])
    r = agent.run("what is 6*7?", use_llm=True)
    assert r.path == "native" and r.planner == "llm"
    assert r.answer == "The answer is 42."
    assert [(s.tool, s.observation, s.ok) for s in r.steps] == [
        ("calculator", "42", True)]
    assert r.routing.provider == "openrouter"
    tool_msg = seen[1][-1]
    assert tool_msg["role"] == "tool" and tool_msg["content"] == "42"


def test_native_rejects_unknown_tool_and_bad_args(monkeypatch):
    _script(monkeypatch, [
        {"content": "", "tool_calls": [
            _call("rm_rf", {"path": "/"}, "a"),
            _call("calculator", {"expression": 3}, "b")]},
        {"content": "done", "tool_calls": None},
    ])
    r = agent.run("x", use_llm=True)
    assert [s.ok for s in r.steps] == [False, False]
    assert "unknown tool" in r.steps[0].observation
    assert "must be a string" in r.steps[1].observation


def test_native_malformed_arguments_json(monkeypatch):
    bad = {"id": "c", "type": "function",
           "function": {"name": "calculator", "arguments": "{not json"}}
    _script(monkeypatch, [{"content": "", "tool_calls": [bad]},
                          {"content": "sorry", "tool_calls": None}])
    r = agent.run("x", use_llm=True)
    assert r.steps[0].ok is False and r.answer == "sorry"


def test_native_step_cap(monkeypatch):
    loop = {"content": "", "tool_calls": [_call("calculator", {"expression": "1+1"})]}
    _script(monkeypatch, [loop] * (MAX_NATIVE_STEPS + 5))
    r = agent.run("x", use_llm=True)
    assert r.path == "native" and len(r.steps) == MAX_NATIVE_STEPS
    assert r.answer == "2"


def test_no_tool_provider_falls_back_to_rule(monkeypatch):
    monkeypatch.setattr(llm, "complete_tools",
                        lambda *a, **k: (None, LLMResult("", "mock", "mock", [])))
    monkeypatch.setattr(llm, "complete_json",
                        lambda *a, **k: (None, LLMResult("", "mock", "mock", [])))
    r = agent.run("What is 15% of 240?", use_llm=True)
    assert r.path == "offline" and r.answer == "36"


def test_json_planner_path_label(monkeypatch):
    monkeypatch.setattr(llm, "complete_tools",
                        lambda *a, **k: (None, LLMResult("", "mock", "mock", [])))
    plan = [{"thought": "t", "tool": "calculator", "args": {"expression": "2+2"}}]
    monkeypatch.setattr(llm, "complete_json",
                        lambda *a, **k: (plan, LLMResult("", "ollama", "m", [])))
    r = agent.run("anything", use_llm=True)
    assert r.path == "json-planner" and r.answer == "4"


def test_rule_only_is_offline():
    r = agent.run("What is 15% of 240?", use_llm=False)
    assert r.path == "offline"


def test_api_reports_path(monkeypatch):
    from fastapi.testclient import TestClient

    from agent_sandbox.api import app
    body = TestClient(app).post(
        "/run", json={"query": "What is 15% of 240?", "use_llm": False}).json()
    assert body["path"] == "offline" and body["answer"] == "36"
