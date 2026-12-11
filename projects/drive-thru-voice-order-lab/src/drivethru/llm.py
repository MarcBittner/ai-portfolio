"""Intent classification through the shared LLM gateway. The model returns one word; code maps it, validates it and runs the tools."""

from __future__ import annotations

import json
import os
import re
import urllib.request

TIMEOUT = 20
INTENTS = ("menu", "add", "remove", "done", "handoff")
SYSTEM = ("You route what a customer says at a drive-thru speaker. Answer with exactly one word: "
          "menu (asks what is available), add (wants an item), remove (wants an item taken off), done (finished ordering), "
          "handoff (refunds, allergies, complaints, wants a person).")


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def call(system: str, user: str, max_tokens: int, visitor: str = "") -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                              "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def one_intent(reply: str) -> str | None:
    words = re.findall(r"[a-z]+", reply.lower())
    return words[0] if words and words[0] in INTENTS else None


def classify(text: str, visitor: str = "") -> tuple[str | None, str, str]:
    reply, tier, label = call(SYSTEM, text[:300], 6, visitor)
    return one_intent(reply), tier, label
