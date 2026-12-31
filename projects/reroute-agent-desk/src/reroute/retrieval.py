"""Hybrid retrieval: BM25 on words plus character trigram overlap, then a grade, then one query rewrite."""
import math
import re

from .world import DOCS

STOP = set("a an and are at be before by for from how in is it its no not of on or the then there to what which with".split())
SYNONYMS = {
    "storage": "demurrage",
    "grace": "free time",
    "fee": "charge",
    "fridge": "reefer",
    "cold": "cold chain reefer",
    "explosive": "flammable hazmat",
    "dangerous": "dangerous goods hazmat",
    "signoff": "approval",
}
GOOD = 2.0


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def _grams(text: str) -> set[str]:
    t = " ".join(words(text))
    return {t[i : i + 3] for i in range(len(t) - 2)}


_DOC_WORDS = {k: words(v) for k, v in DOCS.items()}
_AVG = sum(map(len, _DOC_WORDS.values())) / len(_DOC_WORDS)


def _bm25(query: list[str], doc: list[str]) -> float:
    score = 0.0
    for q in set(query):
        n = sum(q in d for d in _DOC_WORDS.values())
        f = doc.count(q)
        if f:
            idf = math.log(1 + (len(DOCS) - n + 0.5) / (n + 0.5))
            score += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * len(doc) / _AVG))
    return score


def search(query: str, k: int = 2) -> list[tuple[str, float]]:
    q, g = words(query), _grams(query)
    scored = [(d, _bm25(q, w) + 2 * len(g & _grams(DOCS[d])) / (len(g) or 1)) for d, w in _DOC_WORDS.items()]
    scored.sort(key=lambda x: (-x[1], x[0]))
    top = scored[0][1]
    return [(d, round(s, 2)) for d, s in scored[:k] if s >= top * 0.75 and s > 0]


def rewrite(query: str) -> str:
    return " ".join(f"{SYNONYMS.get(w, w)}" for w in words(query))


def grade(query: str, hits: list[tuple[str, float]]) -> bool:
    return bool(hits) and hits[0][1] >= GOOD
