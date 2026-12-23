"""One call to an OpenAI-compatible gateway. Returns None whenever no usable model answered."""

import json
import os
import urllib.request


def complete(system: str, prompt: str, max_tokens: int = 16, timeout: float = 8.0) -> str | None:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        return None
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0}
    req = urllib.request.Request(url + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
        if data.get("x_tier") == "offline":
            return None
        return data["choices"][0]["message"]["content"]
    except (OSError, KeyError, ValueError, IndexError, TypeError):
        return None
