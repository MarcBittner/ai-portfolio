"""Native tool calling: OpenAI-compatible ``tools`` / ``tool_calls`` loop.

The model picks tools through the provider's native function-calling, restricted
to the agent's allowlist. Every call is checked against the tool's schema before
it runs, unknown / out-of-allowlist tools are rejected (and reported back to the
model), and the loop is capped at ``spec.max_steps``. Returns ``None`` when no
tool-capable provider answers, so the caller falls back to the JSON planner.
"""

import json

from agent_factory import llm
from agent_factory.spec import AgentSpec
from agent_factory.tools import TOOLS, ToolError, openai_tools, validate_args


def exec_tool(name: str, args: dict) -> tuple[str, bool]:
    try:
        return TOOLS[name].fn(**args), True
    except (ToolError, TypeError) as exc:
        return f"error: {exc}", False


def run_native(task: str, spec: AgentSpec, execute=exec_tool):
    """Returns ``(steps, answer, result)`` — steps are
    ``(thought, tool, args, observation, ok)`` tuples — or ``None``."""
    allowed = [t for t in spec.tools if t in TOOLS]
    if not allowed:
        return None
    messages: list[dict] = [{"role": "system", "content": spec.system_prompt},
                            {"role": "user", "content": task}]
    tools = openai_tools(allowed)
    steps: list[tuple] = []
    result = None
    answer = ""
    for _ in range(spec.max_steps + 1):
        msg, res = llm.complete_tools(messages, tools, spec.provider_hint, spec.model)
        if msg is None:
            if result is None:
                return None
            break
        result = res
        calls = msg.get("tool_calls") or []
        if not calls:
            answer = (msg.get("content") or "").strip()
            break
        if len(steps) >= spec.max_steps:
            break
        messages.append({"role": "assistant", "content": msg.get("content") or "",
                         "tool_calls": calls})
        for call in calls:
            fn = call.get("function") or {}
            name = str(fn.get("name", ""))
            if len(steps) >= spec.max_steps:
                observation = "error: step cap reached"
            else:
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except (TypeError, ValueError):
                    args = None
                err = ("tool not in allowlist" if name not in allowed
                       else validate_args(name, args))
                if err:
                    observation, ok = f"error: {err}", False
                else:
                    observation, ok = execute(name, args)
                steps.append((str(msg.get("content") or "").strip(), name,
                              args if isinstance(args, dict) else {},
                              observation, ok))
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""),
                             "content": observation})
    if result is None or (not steps and not answer):
        return None
    if not answer:
        good = [s[3] for s in steps if s[4]]
        answer = good[-1] if good else steps[-1][3]
    return steps, answer, result
