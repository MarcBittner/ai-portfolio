import json
import os
import re
import threading
import urllib.request

FAILURES = (OSError, RuntimeError, KeyError, ValueError, TypeError, IndexError, AttributeError)
# A slow gateway must not use up the worker threads that answer everyone else.
_slots = threading.BoundedSemaphore(4)


def gateway(system: str, user: str, visitor: str) -> tuple[str, str]:
    if not _slots.acquire(blocking=False):
        raise RuntimeError("model busy")
    try:
        req = urllib.request.Request(
            os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
            data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                             "max_tokens": 900, "temperature": 0}).encode(),
            headers={"content-type": "application/json", "x-visitor-id": visitor,
                     "user-agent": "training-request-cause-desk"})
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.load(r)
        if d.get("x_tier") == "offline":
            raise RuntimeError("no model available")
        text = d["choices"][0]["message"]["content"]
        if not isinstance(text, str):
            raise TypeError("no text in the answer")
        return text.strip(), str(d.get("x_label") or d.get("model") or "a language model")
    finally:
        _slots.release()


def connected():
    return gateway if os.environ.get("LLM_GATEWAY_URL") else None


def answer_list(answer: str, key: str) -> list:
    m = re.search(r"\{.*\}", answer, re.DOTALL)
    items = json.loads(m.group(0) if m else answer)[key]
    if not isinstance(items, list):
        raise TypeError(f"{key} is not a list")
    return items
