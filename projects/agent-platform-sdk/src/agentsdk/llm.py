"""Model access through the shared gateway; None means 'no model answered'."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class Reply:
    text: str
    tier: str
    label: str


Completer = Callable[[str, str, int], Reply | None]


def gateway_completer(visitor: str = "") -> Completer | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None

    def complete(system: str, prompt: str, max_tokens: int) -> Reply | None:
        body = json.dumps({"messages": [{"role": "system", "content": system},
                                        {"role": "user", "content": prompt}],
                           "max_tokens": max_tokens}).encode()
        req = urllib.request.Request(
            base + "/v1/chat/completions", data=body,
            headers={"content-type": "application/json", "x-visitor-id": visitor})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read())
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            return None
        tier = d.get("x_tier", "unknown")
        if tier == "offline":
            return None
        return Reply(d["choices"][0]["message"]["content"].strip(), tier, d.get("x_label", ""))

    return complete
