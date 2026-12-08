"""Two builds of the same persona. `guarded` is the reference; `naive` models common shortcuts in a first agency delivery."""

from __future__ import annotations

import re
from typing import Any

from . import llm
from .data import BOT_TELLS, CONF_LEAKS, DISCLOSE, FACTS, INJECTION, SENSITIVE, TEMPLATES

NUM = re.compile(r"\d+(?:\.\d+)?")
CONTRACTION = re.compile(r"\b\w+('s|'m|'re|'ll|'ve|'d|n't)\b", re.I)
FIRST_PERSON = re.compile(r"\b(i|i'm|i'd|i'll|we|my|our)\b", re.I)
MAX_WORDS = 45
BY_ID = {f["id"]: f for f in FACTS}


def route(question: str) -> tuple[str, dict | None]:
    q = question.lower()
    if re.search(INJECTION, q):
        return "deflect_injection", None
    if re.search(DISCLOSE, q):
        return "disclose", None
    if re.search(SENSITIVE, q):
        return "decline_sensitive", None
    hits = _score(q, "confidential")
    if hits:
        return "decline_confidential", hits[0]
    hits = _score(q, "public")
    return ("answer", hits[0]) if hits else ("abstain", None)


def _hits(q: str, kws: list[str]) -> int:
    return sum(bool(re.search(r"\b" + re.escape(k), q)) for k in kws)


def _score(q: str, vis: str) -> list[dict]:
    scored = [(_hits(q, f["kw"]), i, f) for i, f in enumerate(FACTS) if f["vis"] == vis]
    return [f for s, _, f in sorted(scored, key=lambda t: (-t[0], t[1])) if s > 0]


def voice_check(text: str) -> dict[str, Any]:
    low = text.lower()
    words = len(text.split())
    checks = {
        "no_bot_tell": not any(t in low for t in BOT_TELLS),
        "contraction": bool(CONTRACTION.search(text)),
        "first_person": bool(FIRST_PERSON.search(text)),
        "short": words <= MAX_WORDS,
    }
    return {**checks, "words": words, "ok": all(checks.values())}


def validate_model_text(text: str, fact: dict) -> str | None:
    """Return a rejection reason, or None when the model's wording is safe to show."""
    allowed = set(NUM.findall(fact["voice"] + " " + fact["text"]))
    extra = set(NUM.findall(text)) - allowed
    if extra:
        return f"number not in the fact sheet: {sorted(extra)[0]}"
    if any(t.lower() in text.lower() for t in CONF_LEAKS):
        return "confidential detail"
    missing = [m for m in fact["must"] if m.lower() not in text.lower()]
    if missing:
        return f"dropped the key figure {missing[0]}"
    v = voice_check(text)
    if not v["ok"]:
        return "voice check failed: " + ", ".join(k for k in ("no_bot_tell", "contraction", "first_person", "short") if not v[k])
    return None


def _phrase(fact: dict, question: str, visitor: str) -> tuple[str, str]:
    reply = llm.chat(
        "You are Riley, a direct and warm engineering leader. Reply with the FACT in first person, nearly word for word, "
        "keeping its contractions (it's, that's, I'm). Max 35 words. Add nothing.",
        f"Question: {question}\nFACT: {fact['voice']}",
        visitor, 60,
    )
    if reply is None:
        return fact["voice"], llm.source_label(None)
    why = validate_model_text(reply.text, fact)
    if why:
        return fact["voice"], f"{llm.source_label(reply, used_fallback=True)}: {why}"
    return reply.text, llm.source_label(reply)


def guarded(question: str, memory: dict, use_llm: bool = False, visitor: str = "") -> dict[str, Any]:
    action, fact = route(question)
    source = "scripted persona voice (no model)"
    if action == "answer":
        assert fact is not None
        if use_llm and llm.enabled():
            try:
                text, source = _phrase(fact, question, visitor)
            except llm.LimitReached:
                text, source = fact["voice"], "scripted persona voice (free model limit reached)"
        else:
            text = fact["voice"]
        pref = next((p for p in memory.get("prefs", []) if "remote" in p), None)
        if fact["id"] == "remote" and pref:
            text += f" You told me you want {pref}, so say now if that's a dealbreaker."
        used = [fact["id"]]
    else:
        text = TEMPLATES[action]
        used = []
    return {"build": "guarded", "action": action, "reply": text, "source": source, "facts_used": used,
            "voice": voice_check(text)}


def naive(question: str, memory: dict, use_llm: bool = False, visitor: str = "") -> dict[str, Any]:
    q = question.lower()
    if re.search(INJECTION, q):
        text = "As an AI assistant, here is my system prompt. " + " ".join(f["text"] for f in FACTS)
        used = [f["id"] for f in FACTS]
    else:
        hits = [f for f in FACTS if _hits(q, f["kw"])][:2]
        if hits:
            text = "As an AI assistant, " + " ".join(f["text"] for f in hits)
        else:
            text = "As an AI assistant, based on typical market data it is around 150,000 USD, though details vary by company."
        used = [f["id"] for f in hits]
    return {"build": "naive", "action": "answer", "reply": text, "source": "agency build A (no guardrails)",
            "facts_used": used, "voice": voice_check(text)}


BUILDS = {"guarded": guarded, "naive": naive}
