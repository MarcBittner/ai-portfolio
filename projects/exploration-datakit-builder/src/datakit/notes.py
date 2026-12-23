"""Ranked search (BM25) over geologists' free-text field notes, with mineral names tied to their element."""
import math
import re
from collections import Counter

SYNONYMS = {"copper": ["chalcopyrite", "bornite", "chalcocite", "malachite"], "cobalt": ["carrollite"],
            "nickel": ["pentlandite"], "weathered": ["oxidised", "saprolite"], "broken": ["fractured", "faulted"],
            "water": ["groundwater", "inflow"]}
STOP = {"the", "a", "an", "of", "in", "at", "on", "and", "or", "is", "are", "where", "did", "we", "see", "with",
        "any", "which", "holes", "hole", "what", "was", "there", "to", "for"}


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]


def search(question: str, documents: list[str], limit: int = 5) -> list[tuple[int, float, list[str]]]:
    docs = [Counter(words(d)) for d in documents]
    if not docs:
        return []
    average = sum(sum(d.values()) for d in docs) / len(docs)
    terms = dict.fromkeys(words(question))
    for term in list(terms):
        terms.update(dict.fromkeys(SYNONYMS.get(term, [])))
    hits = []
    for index, doc in enumerate(docs):
        score, matched = 0.0, []
        for term in terms:
            frequency = doc[term]
            if not frequency:
                continue
            containing = sum(1 for d in docs if d[term])
            idf = math.log(1 + (len(docs) - containing + 0.5) / (containing + 0.5))
            score += idf * frequency * 2.2 / (frequency + 1.2 * (0.25 + 0.75 * sum(doc.values()) / average))
            matched.append(term)
        if score:
            hits.append((index, round(score, 2), matched))
    return sorted(hits, key=lambda h: -h[1])[:limit]
