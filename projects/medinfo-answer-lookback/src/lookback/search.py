"""The assistant's search step (BM25 over whole documents) and the four changes that can be tested on it."""
import math
import re

from . import library

K1, B = 1.2, 0.75
CLOSE_MATCH = 3.0

FIXES = {
    "delete_old": {"name": "Delete superseded versions",
                   "what": "Keep only the newest version of each approved response in the search."},
    "in_force": {"name": "Serve the version in force",
                 "what": "Search only what is approved in the doctor's country on the day of the question."},
    "close_match": {"name": "Require a close match",
                    "what": f"Hand the question to a person when the best search score is below {CLOSE_MATCH:g}."},
    "word_for_word": {"name": "Quote word for word",
                      "what": "Send the approved sentences as they stand. The model may not rephrase them."},
}


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if len(w) > 1 and w not in {"the", "is", "of", "in", "to", "do", "for", "and", "on", "an", "at", "it", "be", "can", "or", "after", "with", "by"}:
            out.append(w[:-1] if w.endswith("s") and len(w) > 3 else w)
    return out


def rank(question: str, country: str, day: str, fix: str | None = None) -> list[dict]:
    """Documents by score. Without a fix the country and the day are ignored, as the assistant ran."""
    docs = library.DOCUMENTS
    if fix == "delete_old":
        newest: dict[str, int] = {}
        for d in docs:
            newest[d["id"]] = max(newest.get(d["id"], 0), d["version"])
        docs = [d for d in docs if d["version"] == newest[d["id"]]]
    elif fix == "in_force":
        docs = library.in_force(country, day)
    bags = [(d, tokens(d["title"] + " " + " ".join(d["sentences"]))) for d in docs]
    mean = sum(len(b) for _, b in bags) / max(len(bags), 1)
    asked = set(tokens(question))
    out = []
    for d, bag in bags:
        score = 0.0
        for w in asked:
            tf = bag.count(w)
            if tf:
                df = sum(w in b for _, b in bags)
                idf = math.log(1 + (len(bags) - df + 0.5) / (df + 0.5))
                score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * len(bag) / mean))
        if score > 0:
            out.append({"doc": library.label(d), "title": d["title"], "score": round(score, 2), "words": len(bag)})
    return sorted(out, key=lambda r: -r["score"])


def serve(question: str, country: str, day: str, fix: str | None = None) -> dict | None:
    ranked = rank(question, country, day, fix)
    if not ranked or (fix == "close_match" and ranked[0]["score"] < CLOSE_MATCH):
        return None
    return library.by_label(ranked[0]["doc"])
