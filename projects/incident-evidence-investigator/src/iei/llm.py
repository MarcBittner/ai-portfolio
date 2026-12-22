import json
import os
import urllib.error
import urllib.request

URL = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "45"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 90) -> dict:
    """One call to an OpenAI-compatible gateway. Raises RuntimeError when no model answer is available."""
    if not URL:
        raise RuntimeError("no model endpoint configured")
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0}
    req = urllib.request.Request(URL + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        raise RuntimeError("model rate limit reached" if e.code == 429 else f"model endpoint HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError) as e:
        raise RuntimeError(f"model endpoint unavailable ({type(e).__name__})") from e
    if d.get("x_tier") == "offline":
        raise RuntimeError("the model endpoint answered from its offline tier")
    return {"text": text, "model": d.get("model", ""), "usage": d.get("usage", {})}
