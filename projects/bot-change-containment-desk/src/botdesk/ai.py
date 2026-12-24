"""One call to an OpenAI-compatible model. Anything unusable raises Unavailable, and the caller uses rules."""
import json
import os
import re
import time
from collections import deque

import httpx

HOURLY_CALLS = 60
calls: deque[float] = deque()


class Unavailable(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def endpoint(base: str) -> str:
    base = base.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")


def ask(system: str, prompt: str, client: httpx.Client | None = None) -> tuple[list[str], str]:
    if not configured():
        raise Unavailable("No hay un modelo configurado.")
    now = time.monotonic()
    while calls and now - calls[0] > 3600:
        calls.popleft()
    if len(calls) >= HOURLY_CALLS:
        raise Unavailable("Se alcanzó el límite de consultas al modelo por hora.")
    calls.append(now)
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": 500}
    if model := os.environ.get("LLM_MODEL"):
        body["model"] = model
    headers = {"authorization": f"Bearer {key}"} if (key := os.environ.get("LLM_API_KEY")) else {}
    try:
        r = (client or httpx).post(endpoint(os.environ["LLM_GATEWAY_URL"]), json=body, headers=headers, timeout=httpx.Timeout(20, connect=4))
        r.raise_for_status()
        d = r.json()
        if d.get("x_tier") == "offline":
            raise Unavailable("El modelo no está disponible.")
        phrases = read_phrases(d["choices"][0]["message"]["content"])
    except httpx.HTTPError:
        raise Unavailable("El modelo no respondió.") from None
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise Unavailable("El modelo respondió algo que no son frases.") from None
    return phrases, str(d.get("x_label") or d.get("model") or "modelo de lenguaje")


def read_phrases(text: str) -> list[str]:
    m = re.search(r"\[.*\]", text, re.DOTALL)
    rows = json.loads(m[0]) if m else None
    phrases = [r.strip() for r in rows or [] if isinstance(r, str) and r.strip()]
    if not phrases:
        raise ValueError("no phrases")
    return phrases
