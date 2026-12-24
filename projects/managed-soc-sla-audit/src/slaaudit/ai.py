"""One call to an OpenAI-compatible address. Every caller has a plain answer ready for when this fails."""
import hashlib
import json
import os
import threading
import urllib.request
from collections.abc import Callable
from http.client import HTTPException


class NoModel(RuntimeError):
    """No address is configured, so nothing was asked."""


Chat = Callable[[str, str], tuple[str, str]]
FAILURES = (OSError, HTTPException, RuntimeError, ValueError, LookupError, TypeError, AttributeError)
_slots = threading.BoundedSemaphore(4)


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def gateway(visitor: str = "") -> Chat:
    def chat(system: str, prompt: str) -> tuple[str, str]:
        base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/").removesuffix("/v1")
        if not base:
            raise NoModel("no model is configured")
        if not _slots.acquire(blocking=False):
            raise RuntimeError("the model is busy")
        try:
            req = urllib.request.Request(
                base + "/v1/chat/completions",
                data=json.dumps({"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 1500,
                                 "messages": [{"role": "system", "content": system},
                                              {"role": "user", "content": prompt}]}).encode(),
                headers={"content-type": "application/json", "user-agent": "managed-soc-sla-audit",
                         "x-visitor-id": hashlib.sha256(visitor.encode()).hexdigest()[:16]})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
        finally:
            _slots.release()
        if d.get("x_tier") == "offline":
            raise RuntimeError("no model is available")
        text = d["choices"][0]["message"]["content"].strip()
        return text, d.get("x_label") or d.get("x_tier") or "Language model"
    return chat
