import json
import os
import time
import urllib.error
import urllib.request

OFFLINE = {"tier": "offline", "label": "no model configured: built-in reference answer"}


def ask(system: str, prompt: str, max_tokens: int = 120, visitor: str = "") -> tuple[str | None, dict]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None, OFFLINE
    request = urllib.request.Request(
        f"{base}/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor or "durable-agent-run"})
    deadline = time.monotonic() + float(os.environ.get("LLM_TIMEOUT", "150"))
    try:
        while True:
            try:
                with urllib.request.urlopen(request, timeout=max(1, deadline - time.monotonic())) as r:
                    data = json.loads(r.read())
                break
            except urllib.error.HTTPError as exc:
                error = json.loads(exc.read() or b"{}").get("error", {})
                if not error.get("retryable") or time.monotonic() + 10 >= deadline:
                    why = error.get("message", f"HTTP {exc.code}")
                    return None, {"tier": "offline", "label": f"model not used ({why}): reference answer"}
                time.sleep(10)
        meta = {"tier": data.get("x_tier", "?"), "label": data.get("x_label", data.get("model", ""))}
        if meta["tier"] == "offline":
            return None, meta
        return data["choices"][0]["message"]["content"].strip(), meta
    except Exception as exc:  # any gateway failure degrades to the labelled reference answer
        why = type(exc).__name__
        return None, {"tier": "offline", "label": f"model unreachable ({why}): reference answer"}
