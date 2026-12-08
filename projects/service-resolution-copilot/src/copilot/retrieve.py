"""Hybrid retrieval over resolved cases: BM25 + hashed n-gram vectors fused by rank, then a product and
error-code rerank. The vector side is an offline stand-in for an embedding model and vector database."""
from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache

from copilot.data import CASES

STOP = {"a", "an", "the", "and", "or", "of", "to", "in", "on", "is", "are", "was", "it", "its",
    "be", "this", "that", "with", "for", "at", "as", "by", "from", "not", "no", "we", "our",
    "my", "i", "you", "your", "has", "have", "had", "do", "does", "did", "when", "after",
    "before", "every", "still", "just", "since", "than", "then"}
DIM = 512
CODE = re.compile(r"\b(E-[A-Z]+|E\d{2}|[BL]\d)\b")
MODES = ("bm25", "vector", "hybrid", "hybrid+rerank")


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if len(w) > 4 and w.endswith(suf):
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


def codes(text: str) -> set[str]:
    return set(CODE.findall(text))


def case_text(c) -> str:
    return " ".join([c[3], c[4], " ".join(c[5])])


class Index:
    def __init__(self, cases=CASES):
        self.cases = cases
        self.docs = [tokens(case_text(c)) for c in cases]
        self.avg = sum(len(d) for d in self.docs) / len(self.docs)
        df: Counter = Counter()
        for d in self.docs:
            df.update(set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.vecs = [self.embed(case_text(c)) for c in cases]

    def bm25(self, q: list[str]) -> list[float]:
        out = []
        for d in self.docs:
            tf = Counter(d)
            s = 0.0
            for t in set(q):
                if t in tf:
                    s += self.idf[t] * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / self.avg))
            out.append(s)
        return out

    @staticmethod
    def embed(text: str) -> dict[int, float]:
        feats: Counter = Counter()
        for w in tokens(text):
            feats[f"w:{w}"] += 1.0
            padded = f"^{w}$"
            for i in range(len(padded) - 2):
                feats[padded[i:i + 3]] += 0.5
        vec: dict[int, float] = {}
        for k, v in feats.items():
            h = int.from_bytes(__import__("hashlib").md5(k.encode()).digest()[:4], "big")
            vec[h % DIM] = vec.get(h % DIM, 0.0) + (v if (h >> 31) & 1 else -v)
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {k: v / norm for k, v in vec.items()}

    def cosine(self, q: dict[int, float]) -> list[float]:
        return [sum(v * d.get(k, 0.0) for k, v in q.items()) for d in self.vecs]

    def search(self, text: str, product: str = "", mode: str = "hybrid+rerank", k: int = 5) -> list[dict]:
        q = tokens(text)
        b = self.bm25(q)
        v = self.cosine(self.embed(text))
        rb = {i: r for r, i in enumerate(sorted(range(len(b)), key=lambda i: -b[i]))}
        rv = {i: r for r, i in enumerate(sorted(range(len(v)), key=lambda i: -v[i]))}
        qcodes = codes(text)
        scores = []
        for i, c in enumerate(self.cases):
            if mode == "bm25":
                s = b[i]
            elif mode == "vector":
                s = v[i]
            else:
                s = 1 / (60 + rb[i]) + 1 / (60 + rv[i])
                if mode == "hybrid+rerank":
                    if product and c[1] == product:
                        s += 0.012
                    elif product:
                        s -= 0.012
                    if c[2] and c[2] in qcodes:
                        s += 0.02
            scores.append(s)
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        top_tokens = set(q)
        out = []
        for i in order:
            c = self.cases[i]
            dset = set(self.docs[i])
            w_all = sum(self.idf.get(t, 1.0) for t in top_tokens) or 1.0
            cover = sum(self.idf.get(t, 0.0) for t in top_tokens if t in dset) / w_all
            out.append({"id": c[0], "title": c[3], "product": c[1], "code": c[2],
                        "score": round(scores[i], 4), "coverage": round(cover, 3),
                        "code_match": bool(c[2] and c[2] in qcodes)})
        return out


@lru_cache(maxsize=1)
def index() -> Index:
    return Index()
