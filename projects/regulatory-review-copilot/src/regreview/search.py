"""Hybrid retrieval: BM25 + hashed-feature embeddings fused by reciprocal rank, then a rerank."""

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass

from regreview.ingest import Corpus, Unit

STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "did",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "its",
        "many",
        "much",
        "of",
        "on",
        "or",
        "that",
        "the",
        "their",
        "they",
        "this",
        "to",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
        "if",
        "than",
        "there",
        "these",
        "those",
        "been",
        "has",
        "have",
        "had",
        "not",
        "no",
        "per",
        "after",
        "before",
    ]
)
_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
DIM = 256
RRF_K = 60


def stem(t: str) -> str:
    for suf in ("ations", "ation", "ing", "ed", "es", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 4:
            return t[: -len(suf)]
    return t


def terms(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(text.lower()) if t not in STOP]


def _bucket(feature: str) -> tuple[int, float]:
    n = int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=8).digest(), "big")
    return n % DIM, 1.0 if (n >> 40) & 1 else -1.0


def embed(text: str) -> list[float]:
    toks = terms(text)
    vec = [0.0] * DIM
    for f in toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:], strict=False)]:
        i, sign = _bucket(f)
        vec[i] += sign
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


@dataclass(frozen=True)
class SearchConfig:
    retrieval: str = "hybrid"
    rerank: bool = True
    depth: int = 8


class Index:
    def __init__(self, corpus: Corpus):
        self.corpus = corpus
        self.units = corpus.units
        self.tf = [Counter(terms(u.index_text)) for u in self.units]
        self.lens = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.lens) / max(1, len(self.lens))
        self.df: Counter = Counter()
        for c in self.tf:
            self.df.update(c.keys())
        n = len(self.units)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in self.df.items()}
        self.max_idf = math.log(1 + (n - 0.5) / 1.5)
        self.vecs = [embed(u.index_text) for u in self.units]

    def weight(self, term: str) -> float:
        return self.idf.get(term, self.max_idf)

    def _bm25(self, qt: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
        scores = [0.0] * len(self.units)
        for t in set(qt):
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i, tf in enumerate(self.tf):
                f = tf.get(t, 0)
                if f:
                    scores[i] += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * self.lens[i] / self.avg))
        return scores

    def _dense(self, query: str) -> list[float]:
        q = embed(query)
        return [sum(x * y for x, y in zip(q, v, strict=True)) for v in self.vecs]

    def coverage(self, qt: list[str], unit_id: int) -> float:
        qs = set(qt)
        total = sum(self.weight(t) for t in qs)
        hit = sum(self.weight(t) for t in qs if t in self.tf[unit_id])
        return hit / total if total else 0.0

    def search(self, query: str, cfg: SearchConfig) -> list[tuple[Unit, float]]:
        qt = terms(query)
        bm, dn = self._bm25(qt), self._dense(query)
        if cfg.retrieval == "bm25":
            fused = bm
        elif cfg.retrieval == "dense":
            fused = dn
        else:
            fused = [0.0] * len(bm)
            for ranking in (_rank(bm), _rank(dn)):
                for r, i in enumerate(ranking):
                    fused[i] += 1.0 / (RRF_K + r + 1)
        order = _rank(fused)[: cfg.depth]
        if cfg.rerank:
            q_bi = {f"{a} {b}" for a, b in zip(qt, qt[1:], strict=False)}

            def score(i: int) -> float:
                text = " ".join(terms(self.units[i].index_text))
                bigrams = sum(1 for g in q_bi if g in text)
                return self.coverage(qt, i) + 0.15 * bigrams

            order = sorted(order, key=lambda i: (-score(i), i))
        return [(self.units[i], fused[i]) for i in order]


def _rank(scores: list[float]) -> list[int]:
    return sorted(range(len(scores)), key=lambda i: (-scores[i], i))
