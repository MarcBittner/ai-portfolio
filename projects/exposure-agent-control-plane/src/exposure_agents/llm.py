"""One call to the shared model gateway to word a briefing; the facts and the checks are code."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .guardrails import clean_reply, problems

SYSTEM = (
    "You write a two-sentence SOC exposure briefing. Use only the facts given. "
    "Do not add facts, ids or numbers. Do not tell anyone to publish, approve or act."
)


def _offline(text: str, label: str) -> dict:
    return {"text": text, "tier": "offline", "label": label, "model_used": False}


def draft(facts: str, template: str, visitor: str = "", timeout: int = 45) -> dict:
    """Ask the gateway to word the briefing. A reply that adds an id, number or instruction is rejected."""
    base = (os.environ.get("LLM_GATEWAY_URL") or "").strip().rstrip("/")
    if not base:
        return _offline(template, "deterministic template (no gateway configured)")
    body = json.dumps({
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Facts: {facts}"},
        ],
        "max_tokens": 90,
    }).encode("utf-8")
    headers = {"content-type": "application/json"}
    if visitor:
        headers["x-visitor-id"] = visitor
    try:
        req = urllib.request.Request(f"{base}/v1/chat/completions", data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        reason = "rate limit reached" if exc.code == 429 else f"gateway HTTP {exc.code}"
        return _offline(template, f"deterministic template ({reason})")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return _offline(template, "deterministic template (gateway unreachable)")

    choices = payload.get("choices") or []
    message = ((choices[0] if choices else {}).get("message") or {}).get("content") or ""
    text = clean_reply(message)
    tier = str(payload.get("x_tier") or "gateway")
    label = str(payload.get("x_label") or "")
    issues = problems(text, facts)
    if issues:
        reason = "; ".join(issues[:2])
        return _offline(template, f"deterministic template (model reply rejected: {reason})")
    return {"text": text, "tier": tier, "label": label, "model_used": tier != "offline"}
