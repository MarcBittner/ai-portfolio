"""Model calls through the shared LLM gateway. Code validates every reply: a note may only use numbers present in the source,
and a suggested event type must be in the vocabulary."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from .pipeline import EVENTS

TIMEOUT = 75
NOTE_SYSTEM = ("In one sentence under 200 characters, say why an analyst covering therapeutics should care about this item. "
               "Use only facts from the text. Do not add numbers that are not in the text.")
TYPE_SYSTEM = "Classify this news item. Answer with exactly one word from: " + ", ".join(EVENTS) + "."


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


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text.replace(",", "")))


def grounded(reply: str, source: str, limit: int = 240) -> bool:
    return bool(reply.strip()) and len(reply) <= limit and numbers(reply) <= numbers(source)


def one_type(reply: str) -> str | None:
    words = re.findall(r"[a-z_]+", reply.lower())
    return words[0] if words and words[0] in EVENTS else None


def template_note(rec: dict) -> str:
    who = rec["company"] or "An unidentified company"
    return f"{who}: {rec['event'].replace('_', ' ')} ({rec['severity']})."
