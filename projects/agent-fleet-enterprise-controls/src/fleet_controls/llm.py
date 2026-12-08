"""Shared-gateway client. The gateway reports which tier answered; the UI shows it."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

RETRIES = 4


@dataclass
class Answer:
    text: str
    tier: str
    label: str
    model: str
    latency_ms: float
    error: str = ""


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, user: str, *, visitor: str = "", max_tokens: int = 140, timeout: float = 90) -> Answer:
    t0 = time.monotonic()
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return Answer("", "none", "no gateway configured", "", 0.0, "LLM_GATEWAY_URL unset")
    body = json.dumps({"messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user}], "max_tokens": max_tokens,
                       "temperature": 0}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < RETRIES - 1:
                time.sleep(min(float(e.headers.get("Retry-After", 10)), 15))
                continue
            why = "gateway busy or visitor limit reached, try again shortly" if e.code == 429 else f"gateway HTTP {e.code}"
            return Answer("", "error", why, "", round((time.monotonic() - t0) * 1000), why)
        except Exception as e:
            return Answer("", "error", "gateway unreachable", "", round((time.monotonic() - t0) * 1000), str(e)[:120])
    return Answer(d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "unknown"),
                  d.get("x_label", ""), d.get("model", ""), round((time.monotonic() - t0) * 1000))
