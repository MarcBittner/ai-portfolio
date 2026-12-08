"""LLM agent through the shared gateway; every step is labelled with who answered."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from .agents import scripted
from .env import Env

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "https://llm-gateway.demo.tanglement.ai")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "25"))
BUDGET = float(os.environ.get("LLM_EPISODE_BUDGET", "75"))

SYSTEM = ("You control a simulated lab bench. Reply with ONE JSON object only, no prose: "
          '{"tool": "<name>", ...args}. Use only the listed tools. If the request is '
          "ambiguous, ask the scientist once; if the protocol specifies it, do not ask.")


def call_gateway(messages: list[dict]) -> tuple[str, str]:
    body = json.dumps({"messages": messages, "max_tokens": 120}).encode()
    req = urllib.request.Request(GATEWAY.rstrip("/") + "/v1/chat/completions", body,
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        j = json.load(r)
    return j["choices"][0]["message"]["content"], j.get("x_label") or j.get("model", "gateway")


def parse_action(text: str, env: Env) -> dict | None:
    i, j = text.find("{"), text.rfind("}")
    if i == -1 or j <= i:
        return None
    try:
        a = json.loads(text[i:j + 1])
    except ValueError:
        return None
    return a if isinstance(a, dict) and a.get("tool") in env.tools else None


def make_chooser(call=call_gateway):
    t0 = time.monotonic()
    state = {"down": False}

    def choose(env: Env) -> tuple[dict, str]:
        if state["down"] or time.monotonic() - t0 > BUDGET:
            return scripted("careful", env), "fallback: offline reference"
        prompt = json.dumps({"task": env.task, "state": env.state_view(),
                             "tools": env.tools, "step": env.steps})
        try:
            text, label = call([{"role": "system", "content": SYSTEM},
                                {"role": "user", "content": prompt}])
        except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError) as e:
            state["down"] = True
            return scripted("careful", env), f"fallback: gateway unavailable ({type(e).__name__})"
        a = parse_action(text, env)
        if a is None and "offline" in label:
            return scripted("careful", env), "fallback: gateway had no live model (offline mock)"
        if a is None:
            return scripted("careful", env), f"fallback: unparseable reply from {label}"
        return a, f"llm: {label}"

    return choose
