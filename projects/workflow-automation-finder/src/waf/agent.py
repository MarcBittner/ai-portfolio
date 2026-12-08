"""Tool-using agent loop over an MCP client session.

Lists the server's tools, hands them to the routed LLM as native tool
definitions, executes each requested call through the MCP client, feeds the result
back, and returns a trace of every step. At most ``MAX_TOOL_CALLS`` calls per run.
"""

import asyncio
import json
import time

from jsonschema import ValidationError, validate
from mcp import ClientSession

from waf import llm
from waf.client import list_tool_specs, open_session
from waf.models import Turn
from waf.narrate import narrate
from waf.planner import customer_of
from waf.tools import mask_secrets
from waf.view import build_view

MAX_TOOL_CALLS = 8
MAX_RESULT_CHARS = 6000
SYSTEM = (
    "You are a forward-deployed engineering assistant with MCP tools. For a customer id, "
    "find automation candidates, list risks, build the integration, validate it against "
    "recorded deliveries, diagnose failures and measure payoff. Call tools in that order "
    "as the task needs, pass the config from build_integration unchanged, never claim an "
    "integration is ready unless validate_integration passed, then give a short answer."
)


def _mask(value):
    if isinstance(value, str):
        return mask_secrets(value)
    if isinstance(value, list):
        return [_mask(v) for v in value]
    if isinstance(value, dict):
        return {k: _mask(v) for k, v in value.items()}
    return value


async def _call(session: ClientSession, name: str, args: dict) -> tuple[bool, dict]:
    res = await session.call_tool(name, args)
    if res.isError:
        text = " ".join(getattr(c, "text", "") for c in res.content)
        return False, {"error": mask_secrets(text)[:500]}
    if res.structuredContent is not None:
        return True, res.structuredContent
    text = " ".join(getattr(c, "text", "") for c in res.content)
    try:
        return True, json.loads(text)
    except ValueError:
        return True, {"text": text}


def _tokens(turn: Turn) -> dict:
    return {"in": turn.tokens_in, "out": turn.tokens_out}


async def run_agent(task: str, *, provider: str | None = "auto",
                    transport: str | None = None, url: str | None = None,
                    visitor: str = "", max_calls: int = MAX_TOOL_CALLS) -> dict:
    max_calls = min(max_calls, MAX_TOOL_CALLS)
    task = mask_secrets(task)
    started = time.monotonic()
    steps: list[dict] = []
    fallbacks: list[str] = []
    messages: list[dict] = [{"role": "user", "content": task}]
    totals = {"in": 0, "out": 0}
    calls_made, answer, last = 0, "", None
    transport = transport or "stdio"

    async with open_session(transport, url) as session:
        specs = await list_tool_specs(session)
        schemas = {s["name"]: s["input_schema"] for s in specs}
        for _ in range(max_calls + 1):
            turn: Turn = await asyncio.to_thread(
                llm.chat_tools, SYSTEM, messages, specs, task, provider)
            last = turn
            fallbacks += [f for f in turn.fallbacks if f not in fallbacks]
            totals["in"] += turn.tokens_in
            totals["out"] += turn.tokens_out
            if not turn.tool_calls:
                answer = turn.text
                break
            messages.append(
                {"role": "assistant", "text": turn.text, "tool_calls": turn.tool_calls})
            for tc in turn.tool_calls:
                step = {
                    "n": len(steps) + 1, "thought": _mask(turn.text), "tool": tc.name,
                    "args": _mask(tc.args), "tokens": _tokens(turn),
                    "llm_ms": turn.latency_ms, "tool_ms": 0, "ok": False, "result": None,
                }
                started_tool = time.monotonic()
                if calls_made >= max_calls:
                    step["result"] = {"error": f"tool-call budget of {max_calls} reached"}
                elif tc.name not in schemas:
                    step["result"] = {"error": f"unknown tool {tc.name!r}"}
                else:
                    try:
                        validate(tc.args, schemas[tc.name])
                    except ValidationError as exc:
                        msg = f"invalid arguments: {exc.message}"
                        step["result"] = {"error": msg[:300]}
                    else:
                        calls_made += 1
                        step["ok"], result = await _call(session, tc.name, tc.args)
                        step["result"] = _mask(result)
                step["tool_ms"] = int((time.monotonic() - started_tool) * 1000)
                steps.append(step)
                content = json.dumps(step["result"])[:MAX_RESULT_CHARS]
                messages.append(
                    {"role": "tool", "id": tc.id, "name": tc.name, "content": content})
        else:
            answer = f"Stopped: reached the {max_calls}-call tool budget."

    view = build_view(customer_of(task), steps)
    narration = await asyncio.to_thread(narrate, view["facts"], visitor) if steps else {
        "text": answer, "source": "template", "label": "Computed summary."}
    return {
        "task": task, "answer": _mask(answer), "view": view, "narration": narration, "steps": steps,
        "tool_calls": calls_made, "provider": last.provider if last else "offline",
        "model": last.model if last else "", "transport": transport,
        "tokens": totals, "fallbacks": fallbacks,
        "latency_ms": int((time.monotonic() - started) * 1000),
    }
