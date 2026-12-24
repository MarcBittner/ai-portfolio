"""Asks a model for a repaired rule. The browser replays whatever comes back before anyone sees it."""
import os
import re
import threading
import time
from collections import deque
from collections.abc import Callable

import httpx

MAX_CODE = 12_000
CALLS_PER_MINUTE = 12

SYSTEM = (
    "You repair one TypeScript module that quotes ICHRA allowances. All money is whole cents. "
    "Reply with the complete repaired module and nothing else. Keep `export function quoteMonth(person, plan, tables)`, "
    "its result fields and the purpose of the change. Make the smallest edit that fixes the listed problems. "
    "Do not special-case single people. No imports except types, no network, no clock, no randomness."
)

Chat = Callable[[str, str], tuple[str, str]]


class Budget:
    """All visitors share one model, so calls are counted together."""

    def __init__(self, per_minute: int = CALLS_PER_MINUTE) -> None:
        self.per_minute = per_minute
        self.times: deque[float] = deque()
        self.lock = threading.Lock()

    def take(self) -> bool:
        with self.lock:
            now = time.monotonic()
            while self.times and now - self.times[0] > 60:
                self.times.popleft()
            if len(self.times) >= self.per_minute:
                return False
            self.times.append(now)
            return True


def gateway(system: str, prompt: str) -> tuple[str, str]:
    body: dict = {
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "max_tokens": 2500,
    }
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    r = httpx.post(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        json=body,
        headers={"user-agent": "ichra-rule-change-gate"},
        timeout=float(os.environ.get("LLM_TIMEOUT", "40")),
    )
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("model") or "Language model")


def module_from(reply: str) -> str:
    fenced = re.search(r"```[a-zA-Z]*\n(.*?)```", reply, re.DOTALL)
    return (fenced.group(1) if fenced else reply).strip() + "\n"


def problem(code: str) -> str:
    if len(code) > MAX_CODE:
        return "The model's reply was too long to be this module."
    if not re.search(r"\bexport\s+(function|const)\s+quoteMonth\b", code):
        return "The model's reply was not a complete module."
    return ""


def repair(code: str, intent: str, problems: list[str], budget: Budget, chat: Chat = gateway) -> dict[str, str]:
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return {"source": "rules", "reason": "No model is connected."}
    if not budget.take():
        return {"source": "rules", "reason": "The model is busy. Try again in a minute."}
    listed = "\n".join(f"- {p}" for p in problems)
    try:
        reply, label = chat(SYSTEM, f"Purpose of the change: {intent}\n\nProblems found:\n{listed}\n\nModule:\n{code}")
        fixed = module_from(reply)
    except (httpx.HTTPError, httpx.InvalidURL, RuntimeError, LookupError, TypeError, ValueError, AttributeError):
        return {"source": "rules", "reason": "The model did not answer."}
    wrong = problem(fixed)
    if wrong:
        return {"source": "rules", "reason": wrong}
    return {"source": "model", "label": label, "code": fixed}
