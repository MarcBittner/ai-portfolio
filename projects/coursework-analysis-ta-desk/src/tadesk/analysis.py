"""Linguistic and document analysis in plain code, so every number can be traced to the text."""

import re

SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
NUMBER = re.compile(r"\$?\d+(?:,\d{3})*(?:\.\d+)?%?")
PASSIVE = re.compile(r"\b(?:is|are|was|were|be|been|being)\s+(?:\w+ly\s+)?\w+(?:ed|en)\b", re.I)
HEDGES = ("might", "may", "could", "perhaps", "possibly", "probably", "somewhat", "seems", "i think", "kind of")
ABSOLUTES = ("always", "never", "guarantee", "guarantees", "guaranteed", "perfectly", "everyone", "eliminate", "eliminates", "no errors")
POSITIVE = {"good", "great", "happy", "thank", "thanks", "helpful", "easy", "fast", "love", "resolved", "improve", "improved"}
NEGATIVE = {"late", "broken", "wrong", "angry", "slow", "failed", "frustrated", "refund", "complaint", "missing", "damaged", "cancel", "disappointed"}
PII = {
    "email address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "phone number": re.compile(r"(?<!\d)(?:\(\d{3}\)\s*|\d{3}[-. ])\d{3}[-. ]\d{4}(?!\d)"),
    "account number": re.compile(r"\bACCT-\d+\b", re.I),
}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE.split(text) if s.strip()]


def syllables(word: str) -> int:
    w = word.lower()
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith("le") and n > 1:
        n -= 1
    return max(n, 1)


def has_term(sentence: str, terms) -> list[str]:
    low = sentence.lower()
    return [t for t in terms if re.search(rf"\b{re.escape(t)}\b", low)]


def numbers(text: str) -> set[str]:
    return {m.rstrip("%").lstrip("$").replace(",", "") for m in NUMBER.findall(text)}


def find_pii(text: str) -> list[dict]:
    return [{"kind": kind, "value": m.group(0)} for kind, rx in PII.items() for m in rx.finditer(text)]


def redact(text: str) -> str:
    for kind, rx in PII.items():
        text = rx.sub(f"[{kind}]", text)
    return text


def profile(text: str) -> dict:
    sents = sentences(text)
    words = WORD.findall(text)
    n_s, n_w = max(len(sents), 1), max(len(words), 1)
    ease = 206.835 - 1.015 * (n_w / n_s) - 84.6 * (sum(syllables(w) for w in words) / n_w)
    low = [w.lower() for w in words]
    pos, neg = sum(w in POSITIVE for w in low), sum(w in NEGATIVE for w in low)
    return {
        "sentences": len(sents),
        "words": len(words),
        "words_per_sentence": round(len(words) / n_s, 1),
        "reading_ease": round(max(0.0, min(100.0, ease)), 1),
        "passive": [s for s in sents if PASSIVE.search(s)],
        "hedged": [s for s in sents if has_term(s, HEDGES)],
        "absolute": [s for s in sents if has_term(s, ABSOLUTES)],
        "sentiment": {"positive_words": pos, "negative_words": neg, "label": "negative" if neg > pos else "positive" if pos > neg else "neutral"},
        "money_and_figures": sorted(set(NUMBER.findall(text))),
        "personal_data": find_pii(text),
    }


def unsupported_figures(submission: str, source: str) -> list[dict]:
    known = numbers(source)
    out = []
    for s in sentences(submission):
        bad = sorted(numbers(s) - known)
        if bad:
            out.append({"sentence": s, "figures": bad})
    return out
