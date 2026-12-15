from __future__ import annotations

import json
import urllib.request

from channelhub import config


def chat(system: str, prompt: str, visitor: str = "") -> str | None:
    base = config.gateway_url()
    if not base:
        return None
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 160,
            }
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:  # noqa: S310
            body = json.loads(resp.read())
        return body["choices"][0]["message"]["content"]
    except Exception:
        return None
