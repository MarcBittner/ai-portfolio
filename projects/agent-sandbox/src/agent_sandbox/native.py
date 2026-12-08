"""Native tool calling: OpenAI-compatible ``tools`` / ``tool_calls`` loop.

The model picks tools through the provider's native function-calling; every call
is checked against the tool's schema before it runs, unknown tools are rejected
(and reported back to the model), and the loop is capped. Returns ``None`` when
no tool-capable provider answers, so the caller falls back to the JSON planner.
"""

import json

from agent_sandbox import llm
from agent_sandbox.tools import openai_tools, validate_args

MAX_NATIVE_STEPS = 6
_SYSTEM = ("You are a ReAct agent. Use the provided tools to answer the question; "
           "call a tool whenever a calculation, conversion, date or lookup is "
           "needed, then reply with the final answer in plain text.")


def run_native(query: str, execute, provider: str | None = "auto",
               model: str | None = None, max_steps: int = MAX_NATIVE_STEPS):
    """Drive the loop. ``execute(name, args) -> (observation, ok)`` runs a tool.

    Returns ``(steps, answer, result)`` where steps are
    ``(thought, tool, args, observation, ok)`` tuples, or ``None``."""
    messages: list[dict] = [{"role": "system", "content": _SYSTEM},
                            {"role": "user", "content": query}]
    tools = openai_tools()
    steps: list[tuple] = []
    result = None
    answer = ""
    for _ in range(max_steps + 1):
        msg, res = llm.complete_tools(messages, tools, provider, model)
        if msg is None:
            if result is None:
                return None
            break
        result = res
        calls = msg.get("tool_calls") or []
        if not calls:
            answer = (msg.get("content") or "").strip()
            break
        if len(steps) >= max_steps:
            break
        messages.append({"role": "assistant", "content": msg.get("content") or "",
                         "tool_calls": calls})
        for call in calls:
            fn = call.get("function") or {}
            name = str(fn.get("name", ""))
            if len(steps) >= max_steps:
                observation = "error: step cap reached"
            else:
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except (TypeError, ValueError):
                    args = None
                err = validate_args(name, args)
                if err:
                    observation, ok = f"error: {err}", False
                else:
                    observation, ok = execute(name, args)
                steps.append((str(msg.get("content") or "").strip(), name,
                              args if isinstance(args, dict) else {},
                              observation, ok))
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""),
                             "content": observation})
    if result is None or not steps and not answer:
        return None
    if not answer:
        good = [s[3] for s in steps if s[4]]
        answer = good[-1] if good else steps[-1][3]
    return steps, answer, result
