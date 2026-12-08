"""Shared LLM gateway client. The model only phrases text; findings, severities and
verdicts come from code. Any failure falls back to a deterministic template and the
label says so."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def _error_body(e: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(e.read()).get("error", {})
    except (ValueError, AttributeError):
        return {}


def chat(system: str, prompt: str, fallback: str, visitor: str = "", max_tokens: int = 110) -> dict:
    base = gateway_url()
    if not base:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (no gateway configured)"}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    d = None
    why = "gateway unreachable"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=100) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            err = _error_body(e)
            if e.code == 429 and err.get("limit") == "busy" and attempt < 3:
                time.sleep(min(float(err.get("retry_after", 5)), 12))
                continue
            why = ("gateway busy" if err.get("limit") == "busy" else "rate limit reached") if e.code == 429 \
                else f"gateway HTTP {e.code}"
            break
        except (OSError, ValueError):
            break
    if d is None:
        return {"text": fallback, "tier": "offline", "label": f"deterministic template ({why})"}
    try:
        text = d["choices"][0]["message"]["content"].strip()
        tier, label = d.get("x_tier", "?"), d.get("x_label", "")
    except (KeyError, IndexError, AttributeError):
        return {"text": fallback, "tier": "offline", "label": "deterministic template (gateway unreachable)"}
    if not text or len(text) > 1200:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (model reply rejected)"}
    if tier == "offline":
        return {"text": fallback, "tier": "offline", "label": "deterministic template (the gateway had no model available)"}
    if tier == "fallback":
        label = label or "answered by a small fallback model"
    return {"text": text, "tier": tier, "label": label}
