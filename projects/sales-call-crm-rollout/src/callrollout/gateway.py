"""One question to a model behind an OpenAI-compatible address. Any failure is a GatewayError, never a guess."""
import json
import os
import re
import threading
import time
from collections import deque
from datetime import date

import httpx

from .bench import PROMPT

PER_HOUR = 60
MODEL_ENV = {"small": "LLM_MODEL_SMALL", "large": "LLM_MODEL_LARGE", "record": "LLM_MODEL_RECORD"}
TIMEOUT_S = 20
recent: deque[float] = deque()
lock = threading.Lock()
Answers = dict[str, tuple[str, str]]


class GatewayError(Exception):
    pass


def ready() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def spend_one() -> None:
    now = time.monotonic()
    with lock:
        while recent and recent[0] < now - 3600:
            recent.popleft()
        if len(recent) >= PER_HOUR:
            raise GatewayError("The model has answered its share for this hour.")
        recent.append(now)


def parse(content: str, fields: list[str]) -> Answers:
    found = re.search(r"\{.*\}", content, re.DOTALL)
    try:
        got = json.loads(found[0]) if found else None
    except ValueError:
        got = None
    if not isinstance(got, dict):
        raise GatewayError("The model did not answer in the form we asked for.")
    out = {}
    for f in fields:
        pair = got.get(f)
        if isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str | int) for x in pair):
            out[f] = (str(pair[0]).strip()[:200], str(pair[1]).strip()[:600])
    if not out:
        raise GatewayError("The model did not answer in the form we asked for.")
    return out


def ask(size: str, fields: list[str], text: str, day: date, limit: bool = True) -> tuple[Answers, str]:
    """Answers per field and the name of whatever answered."""
    if not ready():
        raise GatewayError("No model is connected.")
    if limit:
        spend_one()
    model = os.environ.get(MODEL_ENV[size]) or size
    body = {"model": model, "temperature": 0, "max_tokens": 800, "messages": [
        {"role": "system", "content": PROMPT + '\nAnswer with one JSON object only: {"field": ["value", "quote"]}.'},
        {"role": "user", "content": f"Fields asked: {', '.join(fields)}\nCall date: {day} ({day:%A})\nCall:\n{text}"}]}
    headers = {"user-agent": "sales-call-crm-rollout"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    try:
        r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, headers=headers,
                       timeout=TIMEOUT_S)
        r.raise_for_status()
        got = r.json()
        content = got["choices"][0]["message"]["content"]
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError) as e:
        raise GatewayError("The model cannot be reached.") from e
    if got.get("x_tier") == "offline" or not isinstance(content, str):
        raise GatewayError("No model is available behind the address.")
    return parse(content, fields), str(got.get("x_label") or got.get("model") or model)
