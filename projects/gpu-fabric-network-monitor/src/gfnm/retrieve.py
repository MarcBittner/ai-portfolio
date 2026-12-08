"""BM25 over runbook sections (stdlib)."""
from __future__ import annotations

import math
import re
from collections import Counter

from .runbook import SECTIONS

STOP = {"a", "an", "the", "of", "to", "is", "in", "on", "and", "or", "with", "for", "at", "be", "are",
        "it", "by", "as", "than", "that", "this", "no", "not", "from", "why", "what", "how", "does",
        "do", "when", "if", "while", "up", "out"}


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


class Index:
    def __init__(self, sections: list[dict], k1: float = 1.4, b: float = 0.75):
        self.sections, self.k1, self.b = sections, k1, b
        self.docs = [Counter(tokens((s["title"] + " ") * 3 + s["doc"] + " " + s["text"])) for s in sections]
        self.len = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.len) / len(self.len)
        df: Counter = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 3, doc: str | None = None) -> list[dict]:
        q = tokens(query)
        scored = []
        for i, d in enumerate(self.docs):
            if doc and self.sections[i]["doc"] not in (doc, "FAB-GEN"):
                continue
            s = 0.0
            for t in q:
                f = d.get(t, 0)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            if s > 0:
                scored.append((s, i))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [{**self.sections[i], "score": round(s, 3)} for s, i in scored[:k]]


INDEX = Index(SECTIONS)


def search(query: str, k: int = 3, doc: str | None = None) -> list[dict]:
    return INDEX.search(query, k, doc)
