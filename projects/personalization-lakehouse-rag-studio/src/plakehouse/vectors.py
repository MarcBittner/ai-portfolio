"""Exact nearest-neighbour vector search over hashed bag-of-words embeddings (no neural model: the vectors are lexical)."""

import hashlib
import math
import re

DIM = 1024
STOP = {"the", "and", "for", "with", "from", "that", "this", "are", "has", "into", "its", "your", "can", "must", "only", "every", "when", "such", "not", "all"}


def stem(w: str) -> str:
    for suffix in ("ing", "ed", "s"):
        if len(w) > len(suffix) + 3 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def tokens(text: str) -> list[str]:
    words = [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]
    return words + [a + "_" + b for a, b in zip(words, words[1:], strict=False)]


def embed(text: str) -> list[float]:
    v = [0.0] * DIM
    for t in tokens(text):
        h = int.from_bytes(hashlib.blake2b(t.encode(), digest_size=4).digest(), "big")
        v[h % DIM] += 1.0 if (h >> 8) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class Index:
    def __init__(self, docs: list[tuple[str, str]]):
        self.docs = docs
        self.vecs = [embed(t + " " + b) for t, b in docs]

    def search(self, q: str, k: int = 3) -> list[dict]:
        qv = embed(q)
        scored = sorted(((sum(a * b for a, b in zip(qv, v, strict=True)), i) for i, v in enumerate(self.vecs)), key=lambda x: (-x[0], x[1]))
        return [{"rank": r + 1, "title": self.docs[i][0], "text": self.docs[i][1], "score": round(s, 3)} for r, (s, i) in enumerate(scored[:k]) if s > 0.1]
