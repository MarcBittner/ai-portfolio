"""Hybrid retrieval: BM25 and character-trigram cosine, merged by reciprocal rank."""
from __future__ import annotations

import math
import re
from collections import Counter

from .data import DRUG, PASSAGES

_COMMON = """a an and are as at be been by can do does for from has have how i if in is it its my of on or should than that the there to use was were what when which with would you your"""
STOP = {*_COMMON.split(), DRUG.lower()}


def words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        for suffix in ("ing", "ed", "es", "s"):
            if len(w) > 4 and w.endswith(suffix):
                w = w[: -len(suffix)]
                break
        out.append(w)
    return out


DOCS = {k: words(f"{title} {text}") for k, (title, text) in PASSAGES.items()}
AVG = sum(map(len, DOCS.values())) / len(DOCS)
DF = Counter(w for d in DOCS.values() for w in set(d))


def _grams(ws: list[str]) -> Counter:
    return Counter(f" {w} "[i : i + 3] for w in ws for i in range(len(w)))


GRAMS = {k: _grams(d) for k, d in DOCS.items()}


def bm25(q: list[str]) -> list[str]:
    def score(d: list[str]) -> float:
        tf = Counter(d)
        return math.fsum(math.log(1 + (len(DOCS) - DF[w] + 0.5) / (DF[w] + 0.5)) * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(d) / AVG)) for w in q if tf[w])

    return sorted(DOCS, key=lambda k: -score(DOCS[k]))


def trigram(q: list[str]) -> list[str]:
    qg = _grams(q)

    def cos(g: Counter) -> float:
        dot = sum(v * g[k] for k, v in qg.items())
        return dot / (math.sqrt(sum(v * v for v in qg.values()) * sum(v * v for v in g.values())) or 1)

    return sorted(DOCS, key=lambda k: -cos(GRAMS[k]))


def search(question: str, mode: str = "hybrid", k: int = 3) -> list[str]:
    q = words(question)
    if mode == "trigram":
        return trigram(q)[:k]
    a, b = bm25(q), trigram(q)
    return sorted(DOCS, key=lambda d: -(1.5 / (10 + a.index(d)) + 1 / (10 + b.index(d))))[:k]
