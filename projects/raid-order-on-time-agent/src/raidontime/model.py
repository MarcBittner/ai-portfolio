"""The optional model behind LLM_GATEWAY_URL. Anything it gets wrong in form falls back to the plain writer."""
import asyncio
import hashlib
import json
import os
import re
import time
from collections import OrderedDict

import httpx

from .prompt import STATUS

WAIT_S = 10.0
REST_S = 30.0
PER_MINUTE = 60
AT_ONCE = 5
KEEP = 500

SYSTEM = (
    "You write one short message to a customer about their game order. Use only what the prompt says. "
    'Answer with JSON only: {"status": "done" | "on_time" | "late" | "cannot_confirm", "reply": "at most 60 words"}. '
    'Use "cannot_confirm" when the prompt says the count may be higher and the order must not be called on time or late. '
    "Write counts as N of M, and copy dates and times exactly.")

cache: OrderedDict[str, tuple[str, str]] = OrderedDict()
calls: list[float] = []
resting_until = 0.0


def connected() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def parse(content: str) -> tuple[str, str]:
    m = re.search(r"\{.*\}", content, re.DOTALL)
    d = json.loads(m[0]) if m else {}
    status, reply = d.get("status"), d.get("reply")
    if status not in STATUS or not isinstance(reply, str) or not 0 < len(reply.strip()) <= 700:
        raise ValueError("not in the agreed form")
    return status, reply.strip()


async def ask(client: httpx.AsyncClient, gate: asyncio.Semaphore, prompt: str) -> tuple[tuple[str, str] | None, str]:
    """((status, reply), "") from the model, or (None, why not)."""
    global resting_until
    if not connected():
        return None, "no model is connected"
    key = hashlib.sha256(prompt.encode(errors="replace")).hexdigest()
    if key in cache:
        cache.move_to_end(key)
        return cache[key], ""
    async with gate:
        now = time.monotonic()
        if now < resting_until:
            return None, "the model did not answer a moment ago"
        calls[:] = [t for t in calls if t > now - 60]
        if len(calls) >= PER_MINUTE:
            return None, "the limit of model calls for this minute is used up"
        calls.append(now)
        base = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1")
        body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                "max_tokens": 300}
        if os.environ.get("LLM_MODEL"):
            body["model"] = os.environ["LLM_MODEL"]
        headers = {"authorization": f"Bearer {os.environ['LLM_API_KEY']}"} if os.environ.get("LLM_API_KEY") else {}
        try:
            async with asyncio.timeout(WAIT_S):
                r = await client.post(base + "/v1/chat/completions", json=body, headers=headers)
            r.raise_for_status()
            d = r.json()
            if d.get("x_tier") == "offline":
                raise httpx.HTTPError("offline")
            content = d["choices"][0]["message"]["content"]
        except (httpx.HTTPError, httpx.InvalidURL, TimeoutError, LookupError, TypeError, ValueError, AttributeError):
            resting_until = time.monotonic() + REST_S
            return None, "the model did not answer"
        try:
            cache[key] = parse(content)
        except (ValueError, TypeError, AttributeError):
            return None, "the model did not answer in the agreed form"
        while len(cache) > KEEP:
            cache.popitem(last=False)
        return cache.get(key), ""
