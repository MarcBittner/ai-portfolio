"""Asks a language model at an OpenAI-compatible address for a repair. It only proposes: repair.check_proposal decides."""
import json
import os
import re
import threading
import time

import httpx

from .release import Release

HOUR_CAP = 40
_calls: list[float] = []
_lock = threading.Lock()

SYSTEM = """You repair a release of a deposit posting service. It is one SQL file (SQLite) with sections.
Old and new instances run side by side, an instance can die after any statement, the queue delivers a deposit again
until ACK, late resends happen after ACK, and the release can be rolled back. Two institutions use equal deposit numbers.
ACK, PUBLISH, SKIP IF UNCHANGED (the statement before changed no row: treat as duplicate, commit and ACK) and
SKIP IF FOUND (the SELECT before returned a row) are allowed in handlers. A relay publishes every outbox row.
You may change only the sections migrate, new and rollback. Keep every table the new handler writes and its PUBLISH.
Answer with one JSON object and nothing else:
{"migrate": "...", "new": "...", "rollback": "...", "summary": "one or two plain sentences on what you changed"}"""


class ModelUnavailable(RuntimeError):
    pass


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def _spend() -> None:
    with _lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= HOUR_CAP:
            raise ModelUnavailable("the hourly limit for model calls is reached")
        _calls.append(now)


def propose(release: Release, failures: list[str]) -> tuple[dict, str]:
    if not available():
        raise ModelUnavailable("no model is connected")
    _spend()
    ask = "Failures found by running it:\n- " + "\n- ".join(failures[:6]) + "\n\nThe file:\n" + release.text()
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": ask}],
            "max_tokens": 1800, "temperature": 0}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    try:
        r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, timeout=httpx.Timeout(40, connect=5),
                       headers={"user-agent": "posting-release-signoff"})
        r.raise_for_status()
        data = r.json()
        if data.get("x_tier") == "offline":
            raise ModelUnavailable("no model answered")
        text = data["choices"][0]["message"]["content"]
        label = str(data.get("x_label") or data.get("model") or "language model")[:60]
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise ModelUnavailable("no model answered") from e
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    try:
        parts = json.loads(m.group(0), strict=False) if m else {}
    except ValueError:
        parts = {}
    return parts, label
