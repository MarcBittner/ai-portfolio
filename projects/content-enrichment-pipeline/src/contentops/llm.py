"""Model calls through the shared LLM gateway. Code decides, the model reads and narrates:
a tag must be in the vocabulary and a summary may only use numbers that appear in the article."""

from __future__ import annotations

import json
import os
import re
import urllib.request

from .schema import VOCAB

TIMEOUT = 75
TAG_SYSTEM = "You tag a gear-shop article. Answer with exactly one word from: " + ", ".join(VOCAB) + ". If none fits answer none."
SUMMARY_SYSTEM = ("Write one short sentence (under 200 characters) summarising the article for a product page. "
                  "Use only facts from the text. Do not add numbers that are not in the text.")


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


def one_tag(reply: str) -> str | None:
    words = re.findall(r"[a-z]+", reply.lower())
    return words[0] if words and words[0] in VOCAB else None
