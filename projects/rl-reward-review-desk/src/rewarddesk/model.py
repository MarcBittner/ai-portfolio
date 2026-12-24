"""One call to an OpenAI-compatible gateway. Every failure ends as a SpecError with a reason fit for the screen."""
import os
import threading

import httpx

from .spec import SpecError

TIMEOUT = 25.0
# Each waiting call holds a replayed submission in memory.
slots = threading.BoundedSemaphore(2)


def url() -> str:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    return f"{base.removesuffix('/v1')}/v1/chat/completions" if base else ""


def chat(system: str, prompt: str, visitor: str = "") -> tuple[str, str]:
    if not slots.acquire(blocking=False):
        raise SpecError("the model is busy with other visitors")
    try:
        r = httpx.post(url(), timeout=TIMEOUT, headers={"x-visitor-id": visitor}, json={
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": 500})
        r.raise_for_status()
        d = r.json()
        if d.get("x_tier") == "offline":
            raise SpecError("no model is available right now")
        text = d["choices"][0]["message"]["content"]
        if not isinstance(text, str):
            raise SpecError("the model sent no text")
        return text, f"Written by {d.get('x_label') or d.get('model') or 'the language model'}"
    except httpx.TimeoutException:
        raise SpecError("the model did not answer in time") from None
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        if isinstance(e, SpecError):
            raise
        raise SpecError("the model is unavailable") from None
    finally:
        slots.release()
