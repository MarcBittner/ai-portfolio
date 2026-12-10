"""Shared-gateway client. The model writes a one-line patch; the same grader as everywhere judges it."""

import json
import os
import re
import urllib.error
import urllib.request

from change_evals import harness
from change_evals.tasks import RULES, Task

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
SYSTEM = ("You fix one Python function. Reply with a single Python expression, no def, no return, no prose. "
          "Only arithmetic, comparisons, if/else, string methods, min, max, round, int, len, sum, floor, ceil.")


class GatewayUnavailable(Exception):
    pass


def build_prompt(task: Task, with_knowledge: bool) -> str:
    knowledge = (f"Team rule: {RULES[task.rule][2]}\nNearby code: {task.reference}\n"
                 if with_knowledge else "")
    return (f"Ticket: {task.title}.\n{knowledge}Function: {task.signature}\n"
            "Write the expression it should return.")


def extract(text: str) -> str:
    text = re.sub(r"```[a-z]*", "", text).strip().strip("`")
    for line in text.splitlines():
        line = line.strip().strip("`")
        if line and not line.startswith(("def ", "#")):
            return line.removeprefix("return ").strip()
    return ""


def chat(prompt: str, visitor: str = "") -> tuple[str, str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no gateway configured")
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
            "max_tokens": 60, "temperature": 0}
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise GatewayUnavailable(f"gateway HTTP {e.code}" + (" (busy or visitor limit)" if e.code == 429 else "")) from e
    except (urllib.error.URLError, OSError, ValueError, TimeoutError) as e:
        raise GatewayUnavailable(type(e).__name__) from e
    if d.get("x_tier") == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier (no model)")
    return d["choices"][0]["message"]["content"], d.get("x_tier", "unknown"), d.get("x_label") or d.get("model", "")


def try_task(task: Task, visitor: str = "") -> dict:
    arms = []
    for with_knowledge in (False, True):
        text, tier, label = chat(build_prompt(task, with_knowledge), visitor)
        patch = extract(text)[:300]
        tests = harness.grade(task, patch)
        arms.append({"with_knowledge": with_knowledge, "patch": patch, "tests": tests,
                     "passed": all(t["pass"] for t in tests), "tier": tier, "model": label})
    return {"task": task.id, "arms": arms}
