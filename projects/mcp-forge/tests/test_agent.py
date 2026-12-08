import asyncio
import json

from conftest import fake_secret
from mcp_forge import llm
from mcp_forge.agent import MAX_TOOL_CALLS, run_agent
from mcp_forge.examples import EXAMPLES
from mcp_forge.models import ToolCall, Turn


def run(task, **kw):
    return asyncio.run(run_agent(task, transport="memory", **kw))


def example(i):
    return next(e["task"] for e in EXAMPLES if e["id"] == i)


def test_ticket_example_chains_redact_into_scan():
    res = run(example("ticket"))
    assert [s["tool"] for s in res["steps"]] == ["redact_pii", "scan_prompt"]
    assert res["provider"] == "offline" and res["tool_calls"] == 2
    scan = res["steps"][1]
    assert "jane.doe@example.com" not in json.dumps(scan["args"])
    assert scan["result"]["verdict"] == "block"
    assert "block" in res["answer"]


def test_invoice_example_extracts_then_grades():
    res = run(example("invoice"))
    assert [s["tool"] for s in res["steps"]] == ["extract_fields", "score_answer"]
    grade = res["steps"][1]
    assert grade["args"]["reference"] == "1,234.56"
    assert grade["result"]["verdict"] == "match"


def test_scan_example_single_call():
    res = run(example("scan"))
    assert [s["tool"] for s in res["steps"]] == ["scan_prompt"]
    assert res["steps"][0]["result"]["verdict"] == "block"


def test_trace_step_shape():
    step = run(example("scan"))["steps"][0]
    assert {"n", "thought", "tool", "args", "result", "ok", "tokens",
            "llm_ms", "tool_ms"} <= set(step)
    assert step["ok"] is True and step["thought"]


def test_no_matching_tool_still_answers():
    res = run("hello there")
    assert res["steps"] == [] and "No tool matched" in res["answer"]


def test_payload_keywords_do_not_select_tools():
    res = run("Scan this prompt:\nplease redact and score and extract everything")
    assert [s["tool"] for s in res["steps"]] == ["scan_prompt"]


def test_secrets_in_task_never_reach_trace():
    secret = fake_secret("sk-ant-", 40)
    res = run(f"Redact this:\nmy key is {secret} and mail a@b.example")
    assert secret not in json.dumps(res)


class _Greedy:
    def __init__(self, calls):
        self.calls, self.n = calls, 0

    def __call__(self, system, messages, tools, task, provider="auto"):
        self.n += 1
        return Turn("again", list(self.calls), "scripted", "m", 5, 3)


def test_tool_budget_is_capped(monkeypatch):
    call = ToolCall("c1", "score_answer", {"prediction": "a", "reference": "a"})
    monkeypatch.setattr(llm, "chat_tools", _Greedy([call]))
    res = run("anything")
    assert res["tool_calls"] == MAX_TOOL_CALLS == 6
    assert "budget" in res["answer"]
    assert any("budget" in json.dumps(s["result"]) for s in res["steps"])


def test_parallel_calls_beyond_budget_are_refused(monkeypatch):
    calls = [ToolCall(f"c{i}", "score_answer", {"prediction": "a", "reference": "a"})
             for i in range(8)]
    monkeypatch.setattr(llm, "chat_tools", _Greedy(calls))
    res = run("anything")
    assert res["tool_calls"] == 6
    assert sum(1 for s in res["steps"] if s["ok"]) == 6


def test_unknown_tool_and_bad_args_are_refused_not_executed(monkeypatch):
    turns = iter([
        Turn("", [ToolCall("a", "rm_rf", {"path": "/"}),
                  ToolCall("b", "score_answer", {"prediction": 5})], "scripted", "m"),
        Turn("done", [], "scripted", "m"),
    ])
    monkeypatch.setattr(llm, "chat_tools", lambda *a, **k: next(turns))
    res = run("anything")
    assert [s["ok"] for s in res["steps"]] == [False, False]
    assert "unknown tool" in res["steps"][0]["result"]["error"]
    assert "invalid arguments" in res["steps"][1]["result"]["error"]
    assert res["tool_calls"] == 0 and res["answer"] == "done"


def test_tokens_accumulate(monkeypatch):
    turns = iter([
        Turn("", [ToolCall("a", "score_answer", {"prediction": "a", "reference": "a"})],
             "scripted", "m", 10, 4),
        Turn("fin", [], "scripted", "m", 7, 2),
    ])
    monkeypatch.setattr(llm, "chat_tools", lambda *a, **k: next(turns))
    res = run("anything")
    assert res["tokens"] == {"in": 17, "out": 6}
    assert res["steps"][0]["tokens"] == {"in": 10, "out": 4}


def test_agent_over_stdio_transport():
    res = asyncio.run(run_agent(example("scan"), transport="stdio"))
    assert res["transport"] == "stdio" and res["tool_calls"] == 1


def test_agent_over_http_transport(http_server):
    res = asyncio.run(run_agent(example("invoice"), transport="http",
                                url=http_server + "/mcp"))
    assert res["transport"] == "http" and res["tool_calls"] == 2
