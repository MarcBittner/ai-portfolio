"""Shared LLM gateway client. The model writes code for the live agent and phrases explanations; findings and decisions
come from code. Any failure falls back to a deterministic template and the
label says so."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

RETRY_CAP = 8.0


def _error_info(e: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(e.read()).get("error", {})
    except (OSError, ValueError, AttributeError):
        return {}


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def chat(system: str, prompt: str, fallback: str, visitor: str = "", max_tokens: int = 220, timeout: float = 60) -> dict:
    base = gateway_url()
    if not base:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (no gateway configured)"}
    body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode()
    for attempt in range(3):
        req = urllib.request.Request(base + "/v1/chat/completions", data=body, headers={"content-type": "application/json", "x-visitor-id": visitor})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read())
            text = d["choices"][0]["message"]["content"].strip()
            tier, label = d.get("x_tier", "?"), d.get("x_label", "")
            break
        except urllib.error.HTTPError as e:
            info = _error_info(e)
            if e.code == 429 and info.get("limit") == "busy" and attempt < 2:
                time.sleep(min(float(info.get("retry_after", 5)), RETRY_CAP))
                continue
            why = ("small model busy" if info.get("limit") == "busy" else "rate limit reached") if e.code == 429 else f"gateway HTTP {e.code}"
            return {"text": fallback, "tier": "offline", "label": f"deterministic template ({why})"}
        except (OSError, KeyError, ValueError, IndexError):
            return {"text": fallback, "tier": "offline", "label": "deterministic template (gateway unreachable)"}
    if not text or len(text) > 1200:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (model reply rejected)"}
    if tier in ("fallback", "offline"):
        label = label or "answered by a small fallback model"
    return {"text": text, "tier": tier, "label": label}
