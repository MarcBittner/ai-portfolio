"""Narration through the shared LLM gateway. Failures return None, never raise."""

import json
import os
import time
import urllib.error
import urllib.request

SYSTEM = ("You are a fleet reliability engineer. Explain the finding in one or two short sentences, "
          "using only the facts given. Use the numbers and ids exactly as written.")


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def build_prompt(facts: str, task: str = "finding") -> str:
    if task == "monthly":
        return (f"Facts:\n{facts}\nWrite a two-sentence monthly compliance status for an auditor. "
                "Keep every number as written and mention the open POA&M items "
                "(POA&M means plan of action and milestones). The agents' reported share "
                "is separate from the verified share.")
    return (f"Facts:\n{facts}\nRestate this for an on-call SRE in two sentences: "
            "keep the cause exactly as given, then say what to change.")


def _retryable(exc: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(exc.read()).get("error", {}).get("retryable"))
    except ValueError:
        return False


def narrate(prompt: str, visitor: str = "", retried: bool = False, max_tokens: int = 60) -> dict | None:
    url = gateway_url()
    if not url:
        return None
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "100"))) as r:  # noqa: S310
            data = json.loads(r.read().decode())
        return {"text": data["choices"][0]["message"]["content"].strip(),
                "tier": data.get("x_tier", "unknown"), "model": data.get("model", ""),
                "label": data.get("x_label", "")}
    except urllib.error.HTTPError as exc:
        if exc.code == 429 and not retried and _retryable(exc):
            time.sleep(min(float(exc.headers.get("Retry-After", "5")), 10))
            return narrate(prompt, visitor, retried=True, max_tokens=max_tokens)
        return {"error": f"gateway HTTP {exc.code}", "tier": "error"}
    except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError) as exc:
        return {"error": type(exc).__name__, "tier": "error"}
