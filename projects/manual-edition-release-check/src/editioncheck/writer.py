"""Who writes an answer: a recorded Claude answer, a live gateway model, or a plain rule."""

import hashlib
import json
import os
import re
import urllib.request
from functools import lru_cache
from pathlib import Path

from .search import words

SYSTEM = ("You are the maintenance assistant for a packing line. Answer the technician from the manual passages only, "
          "in at most 80 words, as plain text. Give exact values with their units. If a passage carries a WARNING for "
          "this job, begin with it. If the passages do not answer the question, reply exactly: Not in the manual.")
RECORDINGS = Path(__file__).parent / "recordings.json"
RECORDED_MODEL = "claude-sonnet"


def prompt(question: str, passages: list[dict]) -> str:
    blocks = "\n\n".join(f"[page {p['page']}] {p['text']}" for p in passages)
    return f"Manual passages:\n\n{blocks}\n\nQuestion: {question}"


def key(question: str, passages: list[dict]) -> str:
    return hashlib.sha256(f"{SYSTEM}\n{prompt(question, passages)}".encode()).hexdigest()[:16]


@lru_cache(maxsize=1)
def recordings() -> dict:
    return json.loads(RECORDINGS.read_text()) if RECORDINGS.exists() else {"answers": {}}


def recorded(question: str, passages: list[dict]) -> dict | None:
    entry = recordings()["answers"].get(key(question, passages))
    if not entry:
        return None
    return {"answer": entry["answer"], "writer": "recorded", "model": recordings()["model"]}


def rule_based(question: str, passages: list[dict]) -> dict:
    """The sentences of the found passages that share most words with the question, warnings first."""
    asked = set(words(question))
    sentences = [s for p in passages for s in re.split(r"(?<=[.:])\s+", p["text"])]
    warned = [s for s in sentences if s.startswith("WARNING")]
    rest = sorted((s for s in sentences if s not in warned), key=lambda s: -len(asked & set(words(s))))
    text = " ".join([*warned, *rest[:2]]) or "Not in the manual."
    return {"answer": text, "writer": "rule", "model": "no model"}


def gateway(question: str, passages: list[dict], visitor: str = "") -> dict:
    body = {"messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt(question, passages)}],
            "max_tokens": 250, "temperature": 0}
    req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=20) as r:
        reply = json.loads(r.read())
    text = reply["choices"][0]["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty reply")
    name = reply.get("model") or reply.get("x_label") or "model not named by the gateway"
    return {"answer": text.strip()[:1200], "writer": "live", "model": str(name)[:60]}
