"""Client for a shared OpenAI-compatible model gateway. The caller shows which tier answered."""
import json
import os
import urllib.error
import urllib.request

DEFAULT_URL = "https://llm-gateway.demo.tanglement.ai"
SYSTEM = "You are a coding and operations assistant. Answer in exactly the format asked, with no explanation."


def ask(prompt: str, visitor: str) -> tuple[str, str] | None:
    req = urllib.request.Request(
        os.environ.get("LLM_GATEWAY_URL", DEFAULT_URL).rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:  # noqa: S310
            d = json.loads(r.read())
        if d["x_tier"] == "offline":
            return None
        return d["choices"][0]["message"]["content"], str(d.get("x_label") or d["x_tier"])
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return None
