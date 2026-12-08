"""Hybrid retrieval over sections: pure-Python BM25 + hashed char-trigram vectors, fused with RRF."""
import hashlib
import math
from collections import Counter

from sqa.kb import Section
from sqa.text import content_stems

DIM = 512
RRF_K = 60
METHODS = ("bm25", "dense", "hybrid")


def _vec(stems: list[str]) -> list[float]:
    v = [0.0] * DIM
    flat = " ".join(stems)
    for i in range(max(1, len(flat) - 2)):
        h = int.from_bytes(hashlib.blake2b(flat[i:i + 3].encode(), digest_size=8).digest(), "big")
        v[h % DIM] += 1.0 if (h >> 40) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class Index:
    def __init__(self, sections: list[Section]):
        self.sections = sections
        self.stems = [content_stems(f"{s.heading}. {s.text}") for s in sections]
        self.sets = [set(t) for t in self.stems]
        self.tf = [Counter(t) for t in self.stems]
        self.df = Counter(t for s in self.sets for t in s)
        self.lens = [len(t) for t in self.stems]
        self.avg = sum(self.lens) / len(self.lens)
        self.vecs = [_vec(t) for t in self.stems]
        self.n = len(sections)

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def _bm25(self, q: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
        out = [0.0] * self.n
        for t in sorted(set(q)):
            if not self.df.get(t):
                continue
            idf = self.idf(t)
            for i in range(self.n):
                f = self.tf[i].get(t, 0)
                if f:
                    out[i] += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * self.lens[i] / self.avg))
        return out

    def _dense(self, q: list[str]) -> list[float]:
        qv = _vec(q)
        return [sum(a * b for a, b in zip(qv, v, strict=True)) for v in self.vecs]

    @staticmethod
    def _rank(scores: list[float]) -> list[int]:
        return sorted(range(len(scores)), key=lambda i: (-scores[i], i))

    def search(self, question: str, method: str = "hybrid", k: int = 5) -> list[tuple[int, float]]:
        q = content_stems(question)
        bm, de = self._bm25(q), self._dense(q)
        if method == "bm25":
            s = bm
        elif method == "dense":
            s = de
        elif method == "hybrid":
            s = [0.0] * self.n
            for ranking in (self._rank(bm), self._rank(de)):
                for r, i in enumerate(ranking):
                    s[i] += 1.0 / (RRF_K + r + 1)
        else:
            raise ValueError(f"unknown retrieval method: {method}")
        return [(i, s[i]) for i in self._rank(s)[:k]]

    def top_ids(self, question: str, method: str, k: int) -> list[str]:
        return [self.sections[i].id for i, _ in self.search(question, method, k)]
