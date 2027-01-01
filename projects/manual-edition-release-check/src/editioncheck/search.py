"""Keyword search (BM25) over the passages of one version."""

import math
import re
from collections import Counter

TOP = 2
_STOP = set("""a an and are at be before by can do does for from has have how i if in is it its may me must my of on or
should the there this to what when where which with you""".split())  # noqa: SIM905


def words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w not in _STOP:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def search(passages: list[dict], question: str, top: int = TOP) -> list[dict]:
    docs = [Counter(words(p["text"])) for p in passages]
    mean = sum(sum(d.values()) for d in docs) / len(docs)
    scores = [0.0] * len(docs)
    for term in sorted(set(words(question))):
        n = sum(1 for d in docs if term in d)
        if not n:
            continue
        idf = math.log(1 + (len(docs) - n + 0.5) / (n + 0.5))
        for i, d in enumerate(docs):
            f = d[term]
            if f:
                scores[i] += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * sum(d.values()) / mean))
    best = sorted(range(len(docs)), key=lambda i: (-scores[i], i))[:top]
    return [passages[i] for i in best if scores[i] > 0]
