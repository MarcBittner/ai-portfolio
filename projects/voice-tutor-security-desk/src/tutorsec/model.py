"""Tutor reply through an OpenAI-compatible gateway, with a labelled offline line when there is none."""

import json
import os
import urllib.request

OFFLINE = "Good try. Can you say that again in a full sentence?"


def reply(system: str, text: str, visitor: str = "") -> tuple[str, str, str]:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if url:
        body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": text}], "max_tokens": 80}
        req = urllib.request.Request(
            url + "/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"content-type": "application/json", "x-visitor-id": visitor},
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                d = json.loads(r.read())
            return d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "model"), d.get("x_label", "language model")
        except (OSError, ValueError, KeyError, IndexError):
            pass
    return OFFLINE, "offline", "no model answered: fixed practice line"
