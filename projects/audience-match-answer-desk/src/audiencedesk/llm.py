"""Ask the shared gateway to write an answer from the passages, and reject a reply the passages do not back."""
from __future__ import annotations

import json
import os
import re
import urllib.request

SYSTEM = ("Answer the question in at most three short sentences, using only the numbered passages. "
          "After each sentence cite the passage it came from, like [1]. If the passages do not answer it, "
          "reply exactly: NOT IN THE DOCUMENTS.")


def problem(text: str, passages: list[str]) -> str | None:
    cited = [int(n) for n in re.findall(r"\[(\d+)\]", text)]
    if not cited:
        return "it cited no passage"
    if any(n < 1 or n > len(passages) for n in cited):
        return "it cited a passage it was not given"
    source = set(re.findall(r"\d+", " ".join(passages).replace(",", "")))
    said = set(re.findall(r"\d+", re.sub(r"\[\d+\]", "", text).replace(",", "")))
    if said - source:
        return "it stated a number that is in no passage"
    if len(text) > 900:
        return "it was too long"
    return None


def written_answer(question: str, passages: list[str], visitor: str) -> dict:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"text": None, "why": "no model is connected"}
    body = "\n".join(f"[{n}] {p}" for n, p in enumerate(passages, 1)) + f"\n\nQuestion: {question}"
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": body}],
                         "max_tokens": 220, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"].strip()
    except (OSError, KeyError, ValueError, IndexError):
        return {"text": None, "why": "the model did not answer"}
    if "NOT IN THE DOCUMENTS" in text.upper():
        return {"text": None, "why": "the model said the passages do not answer it"}
    why = problem(text, passages)
    return {"text": None, "why": why} if why else {"text": text, "why": d.get("x_label") or d.get("model", "model")}
