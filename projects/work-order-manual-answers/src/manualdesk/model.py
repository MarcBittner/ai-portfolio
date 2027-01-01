"""Three ways to get an answer: a live model behind LLM_GATEWAY_URL, a recorded answer of a real model,
or a plain word-overlap rule. Each result says which one it was."""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from functools import lru_cache
from pathlib import Path

from manualdesk import budget, corpus, retrieve

RECORDED = Path(__file__).with_name("recorded.json")
SYSTEM = ("You help a field crew find what a maintenance manual says. Use only the pages you are given. "
          "Copy sentences exactly. Reply with JSON only.")
MAX_TOKENS = 700


def prompt(question: str, needs, pages) -> str:
    wanted = "\n".join(f"{i}. {n.what}" for i, n in enumerate(needs, 1))
    manual = "\n\n".join(
        f"=== Page {p.number} (revision {p.revised}): {p.title}\n" + "\n".join(corpus.sentences(p))
        for p in pages
    )
    return (
        f"Question: {question}\n\nThe crew needs:\n{wanted}\n\nManual pages:\n{manual}\n\n"
        "For each need, pick the one or two sentences from these pages that tell the crew what to do. "
        "Copy each sentence word for word. If no page covers a need, list its number under \"missing\" and "
        "do not pick a sentence that is about different equipment.\n"
        'Reply: {"claims":[{"need":1,"page":4,"sentence":"..."}],"missing":[2]}'
    )


def key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:24]


@lru_cache
def _recorded() -> dict:
    return json.loads(RECORDED.read_text()) if RECORDED.exists() else {}


def recorded(text: str) -> dict | None:
    return _recorded().get(key(text))


def by_rule(needs, pages) -> str:
    claims = []
    for i, need in enumerate(needs, 1):
        wanted = set(retrieve.tokens(need.query))
        best = max(
            ((len(wanted & set(retrieve.tokens(s))), p.number, s) for p in pages for s in corpus.sentences(p)),
            default=(0, 0, ""),
        )
        if best[0] >= retrieve.MIN_TERMS:
            claims.append({"need": i, "page": best[1], "sentence": best[2]})
    return json.dumps({"claims": claims})


def gateway() -> str:
    # Shared hosts set the URL for every app, so a live call also needs LLM_LIVE=1.
    if os.environ.get("LLM_LIVE") != "1":
        return ""
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def live_ceiling(text: str) -> float:
    # A token is at least one character, so the length is an upper bound on the tokens sent.
    return budget.cost(len(SYSTEM) + len(text), MAX_TOKENS)


def live(text: str) -> tuple[str, int, int]:
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
            "max_tokens": MAX_TOKENS}
    request = urllib.request.Request(gateway() + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.loads(response.read())
    usage = data["usage"]
    return data["choices"][0]["message"]["content"], int(usage["prompt_tokens"]), int(usage["completion_tokens"])
