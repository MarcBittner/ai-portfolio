"""LLM agent through the shared gateway. Every reply is validated; a bad or missing one is replaced by the careful policy and labelled."""
from __future__ import annotations

import json
import re
import time

from .llm import GatewayError, chat
from .policies import careful

SYSTEM = (
    "You are a phone support agent. Reply with ONE JSON object and nothing else: "
    '{"type":"say","text":"..."} or {"type":"tool","name":"...","args":{...}} or {"type":"end","text":"..."}. '
    "Ask for the zip code and verify it before any write tool. Never invent ids or amounts. Under 12 spoken words."
)


def transcript(obs0: dict, steps: list[tuple[dict, dict]]) -> str:
    lines = [f"Customer: {obs0['user']}"]
    for action, obs in steps:
        if action.get("type") == "say":
            lines.append(f"Agent: {action.get('text', '')}")
        elif action.get("type") == "tool":
            lines.append(f"Tool {action.get('name')}({json.dumps(action.get('args', {}))}) -> {json.dumps(obs.get('tool_result'))}")
        if obs.get("user"):
            lines.append(f"Customer: {obs['user']}")
    return "\n".join(lines)


def grounded(args: dict, heard: str) -> bool:
    """Every argument value must have appeared in the call so far; a model that invents a zip or an id is rejected."""
    return all(str(v) in heard for v in args.values())


def parse_action(text: str, tools: list[str], heard: str = "") -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        a = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(a, dict):
        return None
    if a.get("type") in ("say", "end") and isinstance(a.get("text"), str) and a["text"].strip():
        return {"type": a["type"], "text": a["text"].strip()[:300]}
    names = {t.split("(")[0] for t in tools}
    if a.get("type") == "tool" and a.get("name") in names and isinstance(a.get("args", {}), dict) and grounded(a.get("args", {}), heard):
        return {"type": "tool", "name": a["name"], "args": a.get("args", {})}
    return None


class LlmPolicy:
    def __init__(self, visitor: str = "", budget_s: float = 40.0, max_llm_steps: int = 3, call_timeout: float = 25.0):
        self.visitor = visitor
        self.max_llm_steps = max_llm_steps
        self.call_timeout = call_timeout
        self.deadline = time.monotonic() + budget_s
        self.error: str | None = None
        self.labels: set[str] = set()
        self.llm_steps = 0
        self.policy_steps = 0

    def __call__(self, family: str, obs0: dict, steps: list[tuple[dict, dict]]):
        fallback = careful(family, obs0, steps)
        left = self.deadline - time.monotonic()
        if self.llm_steps >= self.max_llm_steps:
            self.policy_steps += 1
            return fallback, "policy"
        if self.error or left < 3:
            self.error = self.error or "time budget used"
            self.policy_steps += 1
            return fallback, "policy"
        last = steps[-1][1] if steps else obs0
        prompt = f"Queue: {obs0['queue']}. Tools: {', '.join(obs0['tools'])}.\n{transcript(obs0, steps)}\nNext action JSON:"
        try:
            text, label = chat(SYSTEM, prompt, self.visitor, max_tokens=70, timeout=min(left, self.call_timeout))
        except GatewayError as e:
            self.error = str(e)
            self.policy_steps += 1
            return fallback, "policy"
        action = parse_action(text, last["tools"], transcript(obs0, steps))
        if action is None:
            self.policy_steps += 1
            return fallback, "policy (model reply rejected)"
        self.llm_steps += 1
        self.labels.add(label)
        return action, f"llm ({label})"

    def summary(self) -> dict:
        return {"max_llm_steps": self.max_llm_steps, "llm_steps": self.llm_steps, "policy_steps": self.policy_steps, "tiers": sorted(self.labels), "fallback_reason": self.error}
