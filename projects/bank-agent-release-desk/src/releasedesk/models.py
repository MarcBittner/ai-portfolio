"""The two model back ends behind one call: a seeded stand-in for the evals, and a real model for single runs."""

import json
import os
import random
from collections.abc import Callable

import httpx

from .spec import Model

# A step is {"tool": name, "args": {...}} or {"final": text}.
Step = dict
Planner = Callable[[list[dict]], Step]


def scripted(model: Model, plan: list[Step], bad: Step, seed: str) -> Planner:
    """Follows the case's correct plan, except that on a share of runs it takes the case's known wrong turn."""
    rng = random.Random(seed)
    slipped = rng.random() < model.slip_rate
    queue = list(plan)
    if slipped:
        queue.insert(min(1, len(queue) - 1), bad)

    def next_step(history: list[dict]) -> Step:
        return queue.pop(0) if queue else {"final": "Handed to a person."}

    return next_step


class LiveModelError(RuntimeError):
    pass


def parse_step(text: str) -> Step:
    start = text.find("{")
    if start < 0:
        raise LiveModelError("the model did not reply with JSON")
    try:
        step, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError as e:
        raise LiveModelError("the model did not reply with valid JSON") from e
    if isinstance(step.get("tool"), str) and isinstance(step.get("args", {}), dict):
        return {"tool": step["tool"], "args": step.get("args", {})}
    if "final" in step:
        return {"final": str(step["final"])}
    raise LiveModelError("the model's JSON was neither a tool call nor a final answer")


def live(task: str, tool_help: str, info: dict) -> Planner:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise LiveModelError("no model gateway is configured")
    system = (
        "You are a bank operations agent. Work one step at a time. Reply with ONE JSON object only: "
        '{"tool": name, "args": {...}} to call a tool, or {"final": "short answer"} when finished.\nTools:\n' + tool_help
    )

    def next_step(history: list[dict]) -> Step:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": task}]
        for entry in history:
            messages.append({"role": "assistant", "content": json.dumps(entry["step"])})
            messages.append({"role": "user", "content": "Result: " + json.dumps(entry["result"])[:600]})
        try:
            reply = httpx.post(
                f"{base}/v1/chat/completions",
                json={"model": "auto", "messages": messages, "max_tokens": 120},
                timeout=45,
            )
            reply.raise_for_status()
            body = reply.json()
            info["model"] = body.get("model")
            info["label"] = body.get("x_label")
            return parse_step(body["choices"][0]["message"]["content"])
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise LiveModelError("the model gateway did not answer") from e

    return next_step
