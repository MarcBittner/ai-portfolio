import json
import os
import urllib.request


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "") -> str:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "internal-ai-request-desk"})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = json.load(r)
    if body.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return body["choices"][0]["message"]["content"].strip()
