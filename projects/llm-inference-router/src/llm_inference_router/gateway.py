"""Live text for the playground comes from the shared free LLM gateway; its tier is reported honestly."""

from __future__ import annotations

import json
import os
import urllib.request

SYSTEM = "You are a concise assistant for telemetry and observability engineers. Answer in at most 3 sentences."


def complete(prompt: str, visitor: str = "") -> dict:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {
            "text": "(no live model configured: provider cost and latency are simulated, text omitted)",
            "tier": "none",
            "label": "No gateway configured",
        }
    body = json.dumps(
        {
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt[:1500]}],
            "max_tokens": 90,
        }
    ).encode()
    req = urllib.request.Request(
        base + "/v1/chat/completions", data=body, headers={"content-type": "application/json", "x-visitor-id": visitor}
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            d = json.loads(r.read())
        return {
            "text": d["choices"][0]["message"]["content"].strip(),
            "tier": d.get("x_tier", "?"),
            "label": d.get("x_label", ""),
        }
    except Exception as e:  # noqa: BLE001 - any gateway failure degrades to a labelled stub
        return {"text": "(gateway unavailable)", "tier": "error", "label": f"Gateway error: {type(e).__name__}"}
