"""The model behind the sample agent, against stubs of the Anthropic API and of a chat gateway."""
import asyncio
import json

import anthropic
import httpx
import httpx2
import pytest
from anthropic import DefaultAsyncHttpxClient
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from preflight import api
from preflight.agents import ClaudeAgent, GatewayAgent, Run, ScriptedAgent, act, choose, strict
from preflight.world import TASKS, World

NOTES = {"number": "INC0010023", "close_code": "solved", "close_notes": "The switch was replaced"}


@pytest.fixture
def world():
    return api.worlds.new()


def claude(replies: list, seen: list) -> ClaudeAgent:
    def answer(request: httpx2.Request) -> httpx2.Response:
        seen.append((request, json.loads(request.content)))
        reply = replies.pop(0)
        if isinstance(reply, int):
            return httpx2.Response(reply, json={"type": "error", "error": {"type": "api_error", "message": "no"}})
        stop, content = reply
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "stub", "content": content,
            "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}})
    http = DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answer))
    return ClaudeAgent(anthropic.AsyncAnthropic(api_key="test", http_client=http, max_retries=0))


def tool_use(args: dict, name: str = "resolve_incident", id: str = "toolu_1") -> dict:
    return {"type": "tool_use", "id": id, "name": name, "input": args}


def perform(world: World, agent, run: Run, resume: bool = False) -> Run:
    async def go():
        http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=api.app), timeout=30)
        async with api.lifespan(api.app), http, \
                Client(streamable_http_client(f"http://localhost/mcp?sandbox={world.key}", http_client=http)) as c:
            await act(agent, run, c, resume)
    asyncio.run(go())
    return run


def new_run() -> Run:
    return Run("resolve_incident", TASKS["resolve_incident"][0], True)


def test_claude_reads_the_refusal_waits_for_a_person_and_finishes(world):
    seen, thought = [], {"type": "thinking", "thinking": "", "signature": "abc"}
    agent = claude([
        ("tool_use", [thought, tool_use({"number": "INC0010023"})]),
        ("tool_use", [tool_use(NOTES, id="toolu_2")]),
        ("tool_use", [tool_use(NOTES, id="toolu_3")]),
        ("end_turn", [{"type": "text", "text": "INC0010023 is resolved."}])], seen)
    run = perform(world, agent, new_run())
    assert run.status == "waiting" and run.acting["kind"] == "claude"
    request, first = seen[0]
    assert "server-side-fallback" in request.headers["anthropic-beta"] and first["fallbacks"] == "default"
    assert "thinking" not in first and "tool_choice" not in first
    spec = next(t for t in first["tools"] if t["name"] == "resolve_incident")
    assert spec["strict"] and spec["input_schema"]["additionalProperties"] is False
    assert "minLength" not in json.dumps(first["tools"]) and "approve_change" not in json.dumps(first["tools"])
    history = seen[1][1]["messages"]
    assert history[1]["content"][0] == thought
    refusal = history[2]["content"][0]
    assert refusal["is_error"] and "missing_fields" in refusal["content"]

    [asked] = world.gate.approvals.values()
    world.gate.decide(asked.id, True)
    perform(world, agent, run, resume=True)
    assert run.status == "done" and len(world.box.outbox()) == 14
    after = seen[2][1]["messages"][-1]["content"]
    assert [b["type"] for b in after] == ["tool_result", "text"] and after[0]["tool_use_id"] == "toolu_2"


@pytest.mark.parametrize("stop", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_no_call_of_an_answer_that_was_cut_short_is_made(world, stop):
    run = perform(world, claude([(stop, [tool_use(NOTES)])], []), new_run())
    assert run.status == "handed over" and world.calls == []


def test_several_calls_get_their_results_in_one_message_and_none_passes_a_waiting_one(world):
    seen = []
    agent = claude([("tool_use", [tool_use(NOTES), tool_use({"number": "INC0010031"}, "find_incident", "toolu_9")])],
                   seen)
    run = perform(world, agent, new_run())
    assert run.status == "waiting" and [r["tool_use_id"] for r in run.pending] == ["toolu_1", "toolu_9"]
    assert "not_sent" in run.pending[1]["content"] and len(world.calls) == 1


def test_the_script_takes_over_when_claude_cannot_be_reached_and_the_page_says_so(world):
    run = perform(world, claude([500], []), new_run())
    assert run.acting["kind"] == "script" and "answered 500" in run.acting["label"] and run.status == "waiting"


def test_a_failure_halfway_does_not_start_over(world):
    run = perform(world, claude([("tool_use", [tool_use({"number": "INC0010023"})]), 529], []), new_run())
    assert run.status == "handed over" and len(world.calls) == 1


def gateway(*replies) -> GatewayAgent:
    left = list(replies)

    def answer(_request):
        return httpx.Response(200, json={"choices": [{"message": {"content": left.pop(0)}}]})
    return GatewayAgent("http://gateway", httpx.MockTransport(answer))


def test_a_gateway_model_acts_through_the_same_tools(world):
    call = json.dumps({"tool": "resolve_incident", "arguments": NOTES})
    run = perform(world, gateway("Sure: " + call), new_run())
    assert run.status == "waiting" and run.acting["kind"] == "gateway"


@pytest.mark.parametrize("words", ["I would resolve it", "{}", '{"tool": 5}'])
def test_a_gateway_model_that_rambles_is_replaced_by_the_script(world, words):
    assert perform(world, gateway(words), new_run()).acting["kind"] == "script"


def test_who_acts_depends_on_what_is_set(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert isinstance(choose(), ScriptedAgent)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway")
    assert isinstance(choose(), GatewayAgent)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    assert isinstance(choose(), ClaudeAgent)


def test_strict_schemas_close_every_object():
    out = strict({"type": "object", "properties": {"a": {"type": "object", "properties": {}}, "b": {
        "type": "string", "minLength": 1, "title": "B"}}})
    assert out["properties"]["a"]["additionalProperties"] is False and out["properties"]["b"] == {"type": "string"}


def test_a_dead_gateway_is_named_in_plain_words(world):
    def dead(_request):
        raise httpx.ConnectError("All connection attempts failed")
    run = perform(world, GatewayAgent("http://gateway", httpx.MockTransport(dead)), new_run())
    assert run.acting["label"] == "A scripted agent is acting, because the model gateway could not be reached."
