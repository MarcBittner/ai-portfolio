"""BM25 retrieval and grounded answers. A model may phrase the answer; code checks it against the source."""

import math
import os
import re
from collections import Counter

import httpx
from pydantic import BaseModel

STOP = {"a", "an", "and", "any", "are", "at", "be", "by", "can", "do", "does", "for", "from", "get", "has",
    "have", "how", "i", "in", "is", "it", "many", "much", "my", "of", "on", "or", "should", "someone", "the",
    "their", "this", "to", "today", "what", "when", "which", "who", "will", "with", "year"}


class Answer(BaseModel):
    answered: bool
    text: str
    source_id: str | None = None
    source_title: str | None = None
    score: float = 0.0
    written_by: str = "extract"


def words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        for end in ("ing", "ed", "es", "s"):
            if w.endswith(end) and len(w) > len(end) + 2:
                w = w[: -len(end)]
                break
        out.append(w)
    return out


def rank(question: str, docs: list[dict]) -> list[tuple[float, dict]]:
    bags = [Counter(words(f"{d['title']} {d['text']}")) for d in docs]
    if not bags:
        return []
    avg = sum(sum(b.values()) for b in bags) / len(bags)
    q = set(words(question))
    scored = []
    for doc, bag in zip(docs, bags):
        size = sum(bag.values())
        score = 0.0
        for term in q:
            n = sum(1 for b in bags if term in b)
            if not bag[term]:
                continue
            idf = math.log(1 + (len(bags) - n + 0.5) / (n + 0.5))
            score += idf * bag[term] * 2.2 / (bag[term] + 1.2 * (0.25 + 0.75 * size / avg))
        scored.append((round(score, 2), doc))
    return sorted(scored, key=lambda s: -s[0])


def _model_text(question: str, source: str) -> str | None:
    url = os.environ.get("LLM_GATEWAY_URL")
    if not url:
        return None
    try:
        reply = httpx.post(f"{url.rstrip('/')}/v1/chat/completions", timeout=8, json={
            "model": os.environ.get("LLM_MODEL", "default"),
            "messages": [{"role": "system", "content": "Answer in one sentence using only the source."},
                         {"role": "user", "content": f"Source: {source}\nQuestion: {question}"}]})
        reply.raise_for_status()
        return reply.json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        return None


def grounded(text: str, source: str) -> bool:
    used = set(words(text))
    known = set(words(source))
    numbers_ok = set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", source))
    return bool(used) and numbers_ok and len(used & known) / len(used) >= 0.6


def answer(question: str, docs: list[dict], min_score: float, current_only: bool) -> Answer:
    pool = [d for d in docs if not (current_only and d["superseded"])]
    ranked = rank(question, pool)
    if not ranked or ranked[0][0] < min_score or ranked[0][0] == 0:
        return Answer(answered=False, text="I cannot answer this from the approved guidance. Ask your supervisor.",
                      score=ranked[0][0] if ranked else 0.0)
    score, doc = ranked[0]
    text, written_by = doc["text"], "extract"
    drafted = _model_text(question, doc["text"])
    if drafted and grounded(drafted, doc["text"]):
        text, written_by = drafted, "model"
    return Answer(answered=True, text=text, source_id=doc["id"], source_title=doc["title"], score=score,
                  written_by=written_by)
