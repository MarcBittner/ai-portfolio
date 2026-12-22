"""The agent loop. Permissions and approvals are enforced here, never left to the prompt."""

import json

from mcp.server.fastmcp import FastMCP

from .models import Planner
from .spec import MODELS, AgentSpec
from .tools import REGISTRY


async def run_agent(spec: AgentSpec, server: FastMCP, planner: Planner, task: str) -> dict:
    model = MODELS[spec.model]
    history: list[dict] = []
    tokens = 0
    millis = 0
    outcome, answer = "step_limit", None

    for _ in range(spec.max_steps):
        step = planner(history)
        # Token and latency figures are estimates from text size, not measurements.
        tokens += 350 + (len(task) + len(json.dumps([h["result"] for h in history]))) // 4
        millis += model.ms_per_step
        if tokens / 1000 * model.usd_per_1k_tokens > spec.max_usd_per_run:
            outcome = "cost_limit"
            break
        if "final" in step:
            outcome, answer = "finished", step["final"]
            break
        name, args = step["tool"], step["args"]
        if name not in spec.tools or name not in REGISTRY:
            history.append({"step": step, "verdict": "refused", "result": "tool not granted to this agent"})
            continue
        if name in spec.approval_required:
            history.append({"step": step, "verdict": "held", "result": "waiting for a human approver"})
            outcome = "awaiting_approval"
            break
        result = await server.call_tool(name, args)
        history.append({"step": step, "verdict": "executed", "result": _plain(result)})

    return {
        "outcome": outcome,
        "answer": answer,
        "steps": history,
        "tokens": tokens,
        "usd": round(tokens / 1000 * model.usd_per_1k_tokens, 5),
        "seconds": round(millis / 1000, 2),
    }


def _plain(result: object) -> object:
    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, list) and result and hasattr(result[0], "text"):
        try:
            return json.loads(result[0].text)
        except json.JSONDecodeError:
            return result[0].text
    return result
