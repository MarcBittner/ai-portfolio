"""Narration through the shared LLM gateway. Failures return None, never raise."""

import json
import os
import time
import urllib.error
import urllib.request

SYSTEM = ("You are a library help assistant. Answer in one or two short sentences using "
          "only the passages. Cite the passage ids in square brackets, like [d01].")


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def build_prompt(question: str, passages: list[tuple[str, str]], computed: str) -> str:
    ctx = "\n".join(f"[{i}] {t}" for i, t in passages)
    extra = f"\nComputed by the system (use these numbers exactly): {computed}" if computed else ""
    return f"Passages:\n{ctx}{extra}\nQuestion: {question}"


def _retryable(exc: urllib.error.HTTPError) -> bool:
    try:
        return bool(json.loads(exc.read()).get("error", {}).get("retryable"))
    except ValueError:
        return False


def narrate(prompt: str, visitor: str = "", retried: bool = False) -> dict | None:
    url = gateway_url()
    if not url:
        return None
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": 60, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "40"))) as r:  # noqa: S310
            data = json.loads(r.read().decode())
        return {"text": data["choices"][0]["message"]["content"].strip(),
                "tier": data.get("x_tier", "unknown"), "model": data.get("model", ""),
                "label": data.get("x_label", "")}
    except urllib.error.HTTPError as exc:
        if exc.code == 429 and not retried and _retryable(exc):
            time.sleep(min(float(exc.headers.get("Retry-After", "5")), 10))
            return narrate(prompt, visitor, retried=True)
        return {"error": f"gateway HTTP {exc.code}", "tier": "error"}
    except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError) as exc:
        return {"error": type(exc).__name__, "tier": "error"}
