"""Keyword (BM25), vector (LSA over TF-IDF) and fused retrieval, with legal filters."""
import math
import re
from collections import Counter

import numpy as np

from .ingest import Passage

JURISDICTIONS = ("Kenya", "Zambia", "Malawi", "Nigeria")
MODES = {"keyword": "Keyword only", "vector": "Vector only", "hybrid": "Hybrid",
         "legal": "Hybrid + legal filters"}
STOP = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "can", "do", "does",
    "for", "from", "had", "has", "have", "how", "if", "in", "into", "is", "it", "its",
    "many", "much", "of", "on", "or", "our", "that", "the", "their", "them", "there", "they",
    "this", "to", "under", "was", "we", "what", "when", "where", "which", "who", "will", "with",
    "would", "must", "may",
})


def stem(w: str) -> str:
    for end in ("ations", "ation", "ings", "ing", "ies", "ed", "es", "s"):
        if w.endswith(end) and len(w) - len(end) >= 3:
            return w[: -len(end)] + ("y" if end == "ies" else "")
    return w


def tokens(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower().replace(",", "")) if w not in STOP]


def jurisdiction_of(text: str) -> str:
    named = [j for j in JURISDICTIONS
             if re.search(rf"\b{j}n?\b|\b{j}ian\b|\b{j}an\b", text, re.IGNORECASE)]
    return named[0] if len(named) == 1 else ""


class Index:
    def __init__(self, passages: dict[str, Passage]):
        self.passages = passages
        self.ids = list(passages)
        docs = [tokens(f"{p.juris} {p.title} {p.text}") for p in passages.values()]
        self.tf = [Counter(d) for d in docs]
        self.len = np.array([len(d) for d in docs], dtype=float)
        df = Counter(t for c in self.tf for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.vocab = {t: i for i, t in enumerate(sorted(df))}
        matrix = np.array([self.tfidf(c) for c in self.tf])
        _, _, vt = np.linalg.svd(matrix, full_matrices=False)
        self.basis = vt[: min(48, len(vt))]
        self.vectors = self.unit(matrix @ self.basis.T)

    def tfidf(self, counts: Counter) -> np.ndarray:
        v = np.zeros(len(self.vocab))
        for t, f in counts.items():
            if t in self.vocab:
                v[self.vocab[t]] = (1 + math.log(f)) * self.idf[t]
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    @staticmethod
    def unit(m: np.ndarray) -> np.ndarray:
        return m / np.maximum(np.linalg.norm(m, axis=-1, keepdims=True), 1e-9)

    def bm25(self, q: list[str]) -> np.ndarray:
        avg = self.len.mean()
        out = np.zeros(len(self.ids))
        for i, c in enumerate(self.tf):
            for t in q:
                if t in c:
                    out[i] += self.idf[t] * c[t] * 2.2 / (c[t] + 1.2 * (0.25 + 0.75 * self.len[i] / avg))
        return out

    def dense(self, q: list[str]) -> np.ndarray:
        return self.vectors @ self.unit(self.tfidf(Counter(q)) @ self.basis.T)

    def search(self, question: str, mode: str = "legal", jurisdiction: str = "", k: int = 3) -> list[dict]:
        q = tokens(question)
        runs = {"keyword": [self.bm25(q)], "vector": [self.dense(q)]}.get(mode) or [self.bm25(q), self.dense(q)]
        fused = np.zeros(len(self.ids))
        for scores in runs:
            for rank, i in enumerate(np.argsort(-scores, kind="stable")):
                if scores[i] > 0:
                    fused[i] += 1 / (10 + rank)
        where = (jurisdiction or jurisdiction_of(question)) if mode == "legal" else ""
        hits = []
        for i in np.argsort(-fused, kind="stable"):
            p = self.passages[self.ids[i]]
            if not fused[i] or (mode == "legal" and (p.repealed_by or (where and p.juris != where))):
                continue
            hits.append({"id": p.id, "jurisdiction": p.juris, "kind": p.kind, "title": p.title, "date": p.date,
                         "text": p.text, "repealed_by": p.repealed_by, "score": round(float(fused[i]), 3)})
            if len(hits) == k:
                break
        return hits
