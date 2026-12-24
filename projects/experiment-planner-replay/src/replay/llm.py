"""One call to an OpenAI-compatible address. A failure is an answer without text, never an exception."""

import os
import time
from dataclasses import dataclass

import httpx

PAUSE = 60.0  # seconds without a call after a failed one, so that a dead address does not slow down each week
_quiet_until = 0.0


@dataclass
class Answer:
    text: str = ""
    model: str = ""
    trouble: str = ""


def address() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def ask(system: str, prompt: str, visitor: str = "") -> Answer:
    global _quiet_until
    if time.monotonic() < _quiet_until:
        return Answer(trouble="The model did not answer a moment ago. It is asked again after a minute.")
    answer = _call(system, prompt, visitor)
    if answer.trouble:
        _quiet_until = time.monotonic() + PAUSE
    return answer


def _call(system: str, prompt: str, visitor: str) -> Answer:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 700, "temperature": 0}
    if name := os.environ.get("LLM_MODEL"):
        body["model"] = name
    try:
        r = httpx.post(address() + "/v1/chat/completions", json=body, headers={"x-visitor-id": visitor} if visitor else {},
                       timeout=httpx.Timeout(float(os.environ.get("LLM_TIMEOUT", "25")), connect=5))
        if r.status_code != 200:
            return Answer(trouble=f"The model answered with status {r.status_code}.")
        data = r.json()
        return Answer(str(data["choices"][0]["message"]["content"] or ""), str(data.get("model", ""))[:60])
    except httpx.TimeoutException:
        return Answer(trouble="The model took too long.")
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError):
        return Answer(trouble="The model could not be reached.")
