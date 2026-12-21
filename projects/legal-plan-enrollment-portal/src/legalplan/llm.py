"""Shared LLM gateway client for the member coverage assistant (stdlib only)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from django.conf import settings

SYSTEM_PROMPT = (
    "You write one short plain-language sentence for a legal-plan member. "
    "Use only the facts given. Never add a dollar amount, percentage or waiting period that is not in the facts. "
    "No greeting, no markdown."
)


class GatewayUnavailable(Exception):
    pass


def ask_coverage(facts: list[str], question: str, *, visitor: str, timeout: float = 25.0) -> dict:
    base = settings.LLM_GATEWAY_URL
    if not base:
        raise GatewayUnavailable("LLM_GATEWAY_URL is not set")
    user = "Plan facts:\n" + "\n".join(f"- {fact}" for fact in facts) + f"\n\nQuestion: {question}"
    payload = {
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
        "max_tokens": 64,
    }
    request = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"content-type": "application/json", "x-visitor-id": visitor or "demo-visitor"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise GatewayUnavailable("gateway visitor or daily limit reached; try again later") from exc
        raise GatewayUnavailable(f"gateway answered HTTP {exc.code}") from exc
    except Exception as exc:
        raise GatewayUnavailable(str(exc)) from exc
    try:
        text = str(data["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise GatewayUnavailable("unexpected gateway response shape") from exc
    return {
        "text": text,
        "tier": str(data.get("x_tier", "unknown")),
        "label": str(data.get("x_label", "model")),
        "cached": bool(data.get("x_cached", False)),
    }
