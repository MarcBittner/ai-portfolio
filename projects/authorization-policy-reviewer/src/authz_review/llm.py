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
    except (OSError, ValueError, AttributeError):
        return {}


def chat(system: str, prompt: str, fallback: str, visitor: str = "", max_tokens: int = 100) -> dict:
    base = gateway_url()
    if not base:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (no gateway configured)"}
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
            }
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read())
            text = d["choices"][0]["message"]["content"].strip()
            tier, label = d.get("x_tier", "?"), d.get("x_label", "")
            break
        except urllib.error.HTTPError as e:
            body = _error_body(e)
            if e.code == 429 and body.get("limit") == "busy" and attempt < 2:
                time.sleep(min(float(body.get("retry_after", 10)), 10))
                continue
            if e.code == 429:
                why = "gateway busy" if body.get("limit") == "busy" else "rate limit reached"
            else:
                why = f"gateway HTTP {e.code}"
            return {"text": fallback, "tier": "offline", "label": f"deterministic template ({why})"}
        except (OSError, KeyError, ValueError, IndexError):
            return {"text": fallback, "tier": "offline", "label": "deterministic template (gateway unreachable)"}
    if not text or len(text) > 1200:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (model reply rejected)"}
    if tier in ("fallback", "offline"):
        label = label or "answered by a small fallback model"
    return {"text": text, "tier": tier, "label": label}
