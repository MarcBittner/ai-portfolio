"""The advisor: the model picks an option and phrases a note; code checks both.

The pick is validated against the simulated numbers (feasible, and compared with the true optimum). A note is shown only if every number in it appears in the facts."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

PICK_SYSTEM = "You are a GPU platform engineer choosing a training-infrastructure configuration. Answer with one capital letter only."
NOTE_SYSTEM = "You are a GPU platform engineer. In at most two short sentences, in plain words, say how this run went. Use only the facts given. Do not add numbers that are not in the facts."
TIMEOUT = 75
BUSY_RETRIES = 2


@dataclass
class Answer:
    text: str
    tier: str
    label: str


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def parse_letter(reply: str, letters: str) -> str | None:
    m = re.search(rf"\b([{letters}])\b", reply.strip())
    return m.group(1) if m else None


def _gateway(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def _retryable(exc: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(exc.read())["error"]["retryable"])
    except (ValueError, KeyError, TypeError):
        return False


def ask(system: str, prompt: str, visitor: str = "", max_tokens: int = 60) -> Answer | None:
    """None means no model answer is available; the caller then shows the code-side result with an honest label."""
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Answer("", "offline", "no gateway configured")
    try:
        for attempt in range(BUSY_RETRIES):
            try:
                text, tier, label = _gateway(system, prompt, visitor, max_tokens)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < BUSY_RETRIES - 1 and _retryable(exc):
                    time.sleep(min(int(exc.headers.get("retry-after") or 10), 12))
                    continue
                raise
    except urllib.error.HTTPError as exc:
        return Answer("", "offline", f"gateway busy or limited (HTTP {exc.code})")
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Answer("", "offline", "gateway unreachable")
    if tier == "offline" or not text:
        return Answer("", "offline", label or "gateway offline tier")
    return Answer(text, tier, label)


def pick(goal_text: str, options: list[str], letters: str, visitor: str = "") -> tuple[str | None, Answer]:
    prompt = f"Goal: {goal_text}\nOptions:\n" + "\n".join(options) + "\nWhich letter best meets the goal?"
    ans = ask(PICK_SYSTEM, prompt, visitor, 8)
    return (parse_letter(ans.text, letters) if ans and ans.text else None), ans


def run_facts(r: dict) -> str:
    return (f"{r['label']}: finished {r['done']} of {r['rollouts']} rollouts in {round(r['makespan_s'] / 60)} minutes for ${r['cost_usd']:.2f}, "
            f"with {r['preemptions']} preemptions, {r['lost_gpu_s']} GPU-seconds lost and {r['utilisation_pct']:g}% utilisation.")


def narrate(facts: str, visitor: str = "") -> dict:
    ans = ask(NOTE_SYSTEM, facts, visitor, 70)
    if not ans.text:
        return {"text": facts, "tier": "offline", "label": f"deterministic template ({ans.label})", "grounded": True}
    if not grounded(ans.text, facts):
        return {"text": facts, "tier": ans.tier, "label": f"{ans.label}: reply rejected (stated a number not in the facts), template shown", "grounded": False}
    return {"text": ans.text, "tier": ans.tier, "label": ans.label, "grounded": True}
