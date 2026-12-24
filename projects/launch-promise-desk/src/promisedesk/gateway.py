"""One call to an OpenAI-compatible address. Callers always have a rule-based answer ready."""
import http.client
import json
import os
import time
import urllib.request
from collections import deque

PER_MINUTE = 20
recent: deque[float] = deque()


class Unavailable(Exception):
    """The message is shown to the reader."""


def chat(system: str, prompt: str) -> tuple[str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "")
    if not base:
        raise Unavailable("No model is connected")
    now = time.monotonic()
    while recent and now - recent[0] > 60:
        recent.popleft()
    if len(recent) >= PER_MINUTE:
        raise Unavailable("The model is busy with other visitors")
    recent.append(now)
    body: dict = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                  "max_tokens": 1500, "temperature": 0}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"content-type": "application/json", "user-agent": "launch-promise-desk"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    req = urllib.request.Request(base.rstrip("/").removesuffix("/v1") + "/v1/chat/completions", data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read(1_000_000))
    if d.get("x_tier") == "offline":
        raise Unavailable("No model is available right now")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("model") or "language model"


def ask(call, system: str, prompt: str) -> tuple[str, str]:
    """Runs `call` and turns every way it can fail into Unavailable."""
    if call is None:
        raise Unavailable("No model is connected")
    try:
        text, label = call(system, prompt)
    except Unavailable:
        raise
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise Unavailable("The model could not be reached") from e
    return text, label
