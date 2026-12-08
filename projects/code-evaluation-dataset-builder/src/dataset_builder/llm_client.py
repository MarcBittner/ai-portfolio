"""Shared LLM gateway client. A call never raises; the caller gets the tier that answered, or None."""

import json
import os
import re
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
ATTEMPT_SYSTEM = (
    "You are a careful Python engineer. Reply with one ```python code block that defines the requested "
    "function and nothing else. Allowed imports: math, itertools, collections, re, heapq, bisect."
)
RATIONALE_SYSTEM = "You are a code reviewer. Answer in at most two plain sentences."


def attempt_messages(task) -> list[dict]:
    user = f"{task.prompt}\nDefine `{task.fn}`."
    return [{"role": "system", "content": ATTEMPT_SYSTEM}, {"role": "user", "content": user}]


def rationale_messages(task, code: str, pattern: str, detail: str) -> list[dict]:
    user = (f"Task: {task.title}\nCode:\n{code}\nA verifier found: {pattern}. {detail}\n"
            "In two sentences, say what the bug in this code is.")
    return [{"role": "system", "content": RATIONALE_SYSTEM}, {"role": "user", "content": user}]


ATTEMPT_TOKENS = 220
RATIONALE_TOKENS = 60


def chat(messages: list[dict], max_tokens: int) -> tuple[dict | None, str]:
    """Returns ({"text", "tier", "model", "label"}, "") or (None, why) when no real model answered."""
    if not GATEWAY:
        return None, "no gateway configured"
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps({"messages": messages, "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": os.environ.get("LLM_VISITOR_ID", "")},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            data = json.loads(resp.read().decode())
        tier = data.get("x_tier", "unknown")
        if tier == "offline":
            return None, "the gateway answered from its offline tier"
        return {"text": data["choices"][0]["message"]["content"], "tier": tier,
                "model": data.get("model", ""), "label": data.get("x_label") or ""}, ""
    except urllib.error.HTTPError as exc:
        return None, f"gateway HTTP {exc.code}"
    except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError) as exc:
        return None, f"gateway call failed: {type(exc).__name__}"


def extract_code(text: str) -> str:
    m = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    if m:
        return m.group(1).strip() + "\n"
    m = re.search(r"```(?:python)?\s*\n(.*)", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"
