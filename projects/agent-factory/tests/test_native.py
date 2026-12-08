"""Native tool calling: schema validation, unknown/disallowed tools, step cap,
mocked round-trip (no network)."""

import json

import pytest
from fastapi.testclient import TestClient

from agent_factory import agent, llm
from agent_factory.api import app
from agent_factory.llm import LLMResult
from agent_factory.spec import AgentSpec, template
from agent_factory.tools import openai_tools, validate_args


def _call(name, args, cid="c1"):
    return {"id": cid, "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}


def _script(monkeypatch, replies):
    seen = []
    it = iter(replies)

    def fake(messages, tools, provider="auto", model=None):
        seen.append(([dict(m) for m in messages], tools))
        return next(it), LLMResult("", "openrouter", "m:free", [])

    monkeypatch.setattr(llm, "complete_tools", fake)
    return seen


def _no_native(monkeypatch):
    monkeypatch.setattr(llm, "complete_tools",
                        lambda *a, **k: (None, LLMResult("", "mock", "mock", [])))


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
    assert validate_args("calculator", "x") is not None


def test_openai_tools_respects_allowlist():
    tools = openai_tools(["calculator", "bogus"])
    assert [t["function"]["name"] for t in tools] == ["calculator"]
    assert tools[0]["function"]["parameters"]["required"] == ["expression"]


def test_native_round_trip(monkeypatch):
    seen = _script(monkeypatch, [
        {"content": "", "tool_calls": [_call("calculator", {"expression": "6*7"})]},
        {"content": "The answer is 42.", "tool_calls": None},
    ])
    r = agent.run("what is 6*7?", template("calculator"))
    assert r.path == "native" and r.planner == "llm"
    assert r.answer == "The answer is 42."
    assert [(s.tool, s.observation, s.ok) for s in r.steps] == [
        ("calculator", "42", True)]
    assert r.routing.provider == "openrouter"
    assert seen[1][0][-1] == {"role": "tool", "tool_call_id": "c1", "content": "42"}
    offered = {t["function"]["name"] for t in seen[0][1]}
    assert offered == set(template("calculator").tools)


def test_native_rejects_unknown_disallowed_and_bad_args(monkeypatch):
    spec = AgentSpec(name="mini", tools=["calculator"])
    _script(monkeypatch, [
        {"content": "", "tool_calls": [
            _call("rm_rf", {"path": "/"}, "a"),
            _call("convert", {"value": 1, "from_unit": "km", "to_unit": "m"}, "b"),
            _call("calculator", {"expression": 3}, "c")]},
        {"content": "done", "tool_calls": None},
    ])
    r = agent.run("x", spec)
    assert [s.ok for s in r.steps] == [False, False, False]
    assert all("allowlist" in s.observation for s in r.steps[:2])
    assert "must be a string" in r.steps[2].observation


def test_native_malformed_arguments_json(monkeypatch):
    bad = {"id": "c", "type": "function",
           "function": {"name": "calculator", "arguments": "{not json"}}
    _script(monkeypatch, [{"content": "", "tool_calls": [bad]},
                          {"content": "sorry", "tool_calls": None}])
    r = agent.run("x", template("calculator"))
    assert r.steps[0].ok is False and r.answer == "sorry"


def test_native_step_cap(monkeypatch):
    spec = AgentSpec(name="cap", tools=["calculator"], max_steps=3)
    loop = {"content": "", "tool_calls": [_call("calculator", {"expression": "1+1"})]}
    _script(monkeypatch, [loop] * 10)
    r = agent.run("x", spec)
    assert r.path == "native" and len(r.steps) == 3 and r.answer == "2"


def test_native_output_guardrail_still_applies(monkeypatch):
    _script(monkeypatch, [{"content": "key sk-" + "a" * 30, "tool_calls": None},
                          ])
    r = agent.run("hello", template("assistant"))
    assert r.path == "native" and "sk-" + "a" * 30 not in r.answer


def test_no_tool_provider_falls_back_offline(monkeypatch):
    _no_native(monkeypatch)
    monkeypatch.setattr(llm, "complete_json",
                        lambda *a, **k: (None, LLMResult("", "mock", "mock", [])))
    r = agent.run("what is 12 * (3 + 4)?", template("calculator"))
    assert r.path == "offline" and r.answer == "84"


def test_json_planner_path_label(monkeypatch):
    _no_native(monkeypatch)
    plan = [{"thought": "t", "tool": "calculator", "args": {"expression": "2+2"}}]
    monkeypatch.setattr(llm, "complete_json",
                        lambda *a, **k: (plan, LLMResult("", "ollama", "m", [])))
    monkeypatch.setattr(llm, "complete",
                        lambda *a, **k: LLMResult("four", "ollama", "m", []))
    r = agent.run("anything", template("calculator"))
    assert r.path == "json-planner" and r.answer == "four"


def test_pinned_rule_planner_never_calls_native(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("native must not run")
    monkeypatch.setattr(llm, "complete_tools", boom)
    spec = template("calculator").model_copy(update={"planner": "rule"})
    r = agent.run("what is 12 * (3 + 4)?", spec)
    assert r.path == "offline" and r.answer == "84"


def test_api_and_diagnostics_report_path():
    client = TestClient(app)
    spec = template("calculator").model_copy(update={"planner": "rule"})
    body = client.post("/run", json={"task": "what is 2+3?",
                                     "spec": spec.model_dump()}).json()
    assert body["path"] == "offline"
    diag = client.get("/diagnostics?selftest=false").json()
    assert diag["agent_path"]["active"] in ("native", "json-planner", "offline")
    assert diag["agent_path"]["order"][0] == "native"
