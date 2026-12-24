"""Lets a language model write the policy answer. Returns nothing when it cannot, and the fixed rules answer instead."""

import os
import threading
import time

import httpx

PROMPT = (
    "You are the support assistant of a game shop. Answer the player's question in one short sentence, "
    "using only this policy text. Give the number of days as a figure. Policy: "
)
SLOW = 4.0  # seconds; a batch of 25 tries would keep the visitor waiting for too long
PAUSE = 60.0  # seconds without calls after a failure or a slow answer, so that visitors do not wait


class Writer:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
        self.model = os.environ.get("LLM_MODEL", "default")
        self.key = os.environ.get("LLM_API_KEY", "")
        self.per_day = int(os.environ.get("LLM_DAY_CAP") or 1500)
        self.transport = transport
        self.lock = threading.Lock()
        self.day, self.used, self.paused_until = "", 0, 0.0

    def _may_call(self) -> bool:
        with self.lock:
            today = time.strftime("%Y-%m-%d", time.gmtime())
            if today != self.day:
                self.day, self.used = today, 0
            if not self.url or self.used >= self.per_day or time.monotonic() < self.paused_until:
                return False
            self.used += 1
            return True

    def __call__(self, question: str, policy: str) -> str | None:
        if not self._may_call():
            return None
        base = self.url if self.url.endswith("/v1") else f"{self.url}/v1"
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        body = {
            "model": self.model,
            "max_tokens": 80,
            "messages": [{"role": "system", "content": PROMPT + policy}, {"role": "user", "content": question}],
        }
        began = time.monotonic()
        try:
            with httpx.Client(timeout=8, transport=self.transport) as client:
                reply = client.post(f"{base}/chat/completions", json=body, headers=headers)
                reply.raise_for_status()
                text = str(reply.json()["choices"][0]["message"]["content"]).strip()
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError):
            self.paused_until = time.monotonic() + PAUSE
            return None
        done = time.monotonic()
        if done - began > SLOW:
            self.paused_until = done + PAUSE
        return text[:400] or None
