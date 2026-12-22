"""Keyword (BM25), vector (LSA embeddings) and hybrid (rank fusion) retrieval."""
from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

from .docs import SECTIONS

STOP = {"a", "an", "and", "are", "be", "by", "can", "do", "does", "for", "from", "how", "i", "if", "in", "is", "it", "may", "my", "of", "on", "or", "the", "to", "what", "when", "who", "with"}


def tokens(text: str) -> list[str]:
    return [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def grams(text: str) -> list[str]:
    out = []
    for w in tokens(text):
        p = f" {w} "
        out += [p[i:i + 4] for i in range(len(p) - 3)] or [p]
    return out


class Index:
    def __init__(self, sections=SECTIONS, dims: int = 8):
        self.sections = sections
        texts = [f"{t} {t} {b}" for _, t, b in sections]
        self.words = [Counter(tokens(x)) for x in texts]
        self.avg = sum(sum(c.values()) for c in self.words) / len(self.words)
        counts = [Counter(grams(x)) for x in texts]
        self.vocab = {g: i for i, g in enumerate(sorted({g for c in counts for g in c}))}
        df = Counter(g for c in counts for g in c)
        self.idf = np.array([math.log((1 + len(texts)) / (1 + df[g])) + 1 for g in self.vocab])
        m = np.array([self._tfidf(c) for c in counts])
        _, _, vt = np.linalg.svd(m, full_matrices=False)
        self.basis = vt[:dims]
        self.vectors = np.array([self._embed_row(row) for row in m])

    def _tfidf(self, counts: Counter) -> np.ndarray:
        v = np.zeros(len(self.vocab))
        for g, n in counts.items():
            if g in self.vocab:
                v[self.vocab[g]] = 1 + math.log(n)
        v *= self.idf
        return v / (np.linalg.norm(v) or 1)

    def _embed_row(self, row: np.ndarray) -> np.ndarray:
        e = self.basis @ row
        return e / (np.linalg.norm(e) or 1)

    def keyword(self, q: str) -> list[float]:
        scores = []
        for c in self.words:
            s = 0.0
            for t in set(tokens(q)):
                if t in c:
                    df = sum(t in d for d in self.words)
                    idf = math.log(1 + (len(self.words) - df + 0.5) / (df + 0.5))
                    norm = 1.2 * (0.25 + 0.75 * sum(c.values()) / self.avg)
                    s += idf * c[t] * 2.2 / (c[t] + norm)
            scores.append(s)
        return scores

    def vector(self, q: str) -> list[float]:
        e = self._embed_row(self._tfidf(Counter(grams(q))))
        return [float(x) for x in self.vectors @ e]

    def search(self, q: str, mode: str = "hybrid", k: int = 3) -> list[dict]:
        def order(scores):
            return sorted(range(len(scores)), key=lambda i: -scores[i])

        if mode == "hybrid":
            fused = [0.0] * len(self.sections)
            for scores in (self.keyword(q), self.vector(q)):
                for rank, i in enumerate(order(scores)):
                    if scores[i] > 0:
                        fused[i] += 1 / (10 + rank)
            scores = fused
        else:
            scores = self.keyword(q) if mode == "keyword" else self.vector(q)
        return [{"id": self.sections[i][0], "title": self.sections[i][1],
                 "text": self.sections[i][2], "score": round(scores[i], 3)}
                for i in order(scores)[:k] if scores[i] > 0]


GOLDEN = [
    ("When is my monthly assessment due?", "CCR-6.1"),
    ("How much is the late fee?", "CCR-6.2"),
    ("I am behind, can I pay in instalments?", "CCR-6.3"),
    ("Can the association put a lien on my home?", "CCR-6.4"),
    ("Does a big roof repair need a members vote?", "CCR-7.2"),
    ("How many dogs can I have?", "RULE-2.1"),
    ("Can I leave my boat parked overnight?", "RULE-3.4"),
    ("Do I need permission to repaint the house?", "RULE-4.1"),
    ("When do members gather yearly?", "BYL-3.1"),
    ("How do I see the meeting minutes?", "BYL-5.3"),
]


def evaluate(index: Index) -> dict:
    out = {}
    for mode in ("keyword", "vector", "hybrid"):
        rows = []
        for q, want in GOLDEN:
            got = [h["id"] for h in index.search(q, mode)]
            rows.append({"question": q, "expected": want, "got": got,
                         "rank": got.index(want) + 1 if want in got else None})
        out[mode] = {"hit_at_1": sum(r["rank"] == 1 for r in rows),
                     "hit_at_3": sum(r["rank"] is not None for r in rows),
                     "total": len(rows), "rows": rows}
    return out
