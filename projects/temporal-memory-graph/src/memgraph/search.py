"""Text retrieval: an inverted index with BM25, a character-trigram vector index, and rank fusion."""

import hashlib
import math
import re
from collections import Counter, defaultdict

DIM = 512
STOP = frozenset({"a", "an", "and", "are", "at", "be", "been", "does", "did", "for", "from", "has", "have", "in", "is",
                  "it", "of", "on", "or", "the", "to", "was", "what", "when", "where", "which", "who", "with"})


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def embed(text: str) -> dict[int, float]:
    """Hashed character trigrams, unit length, stored sparse. Not a neural embedding."""
    counts: Counter[int] = Counter()
    for word in tokens(text):
        padded = f"#{word}#"
        for i in range(len(padded) - 2):
            counts[int.from_bytes(hashlib.blake2b(padded[i:i + 3].encode(), digest_size=4).digest(), "big") % DIM] += 1
    norm = math.sqrt(sum(c * c for c in counts.values())) or 1.0
    return {k: c / norm for k, c in counts.items()}


class Index:
    def __init__(self, docs: dict[int, str]):
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)
        self.length: dict[int, int] = {}
        self.vectors: dict[int, dict[int, float]] = {}
        for doc_id, text in docs.items():
            words = tokens(text)
            self.length[doc_id] = len(words)
            for word, n in Counter(words).items():
                self.postings[word][doc_id] = n
            self.vectors[doc_id] = embed(text)
        self.avg = (sum(self.length.values()) / len(self.length)) if self.length else 1.0

    def bm25(self, query: str, k1: float = 1.5, b: float = 0.75) -> list[tuple[int, float]]:
        """Only documents on a query term's posting list are touched."""
        scores: dict[int, float] = defaultdict(float)
        total = len(self.length)
        for word in set(tokens(query)):
            posting = self.postings.get(word, {})
            idf = math.log(1 + (total - len(posting) + 0.5) / (len(posting) + 0.5))
            for doc_id, tf in posting.items():
                norm = tf + k1 * (1 - b + b * self.length[doc_id] / self.avg)
                scores[doc_id] += idf * tf * (k1 + 1) / norm
        return ranked(scores)

    def vector(self, query: str) -> list[tuple[int, float]]:
        q = embed(query)
        scores = {d: math.fsum(w * v.get(k, 0.0) for k, w in q.items()) for d, v in self.vectors.items()}
        return ranked({d: s for d, s in scores.items() if s > 0})


def ranked(scores: dict[int, float]) -> list[tuple[int, float]]:
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


def fuse(*rankings: list[tuple[int, float]], k: int = 60) -> list[tuple[int, float]]:
    """Reciprocal rank fusion: uses positions, so BM25 and cosine scores never need a shared scale."""
    scores: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for pos, (doc_id, _) in enumerate(ranking, 1):
            scores[doc_id] += 1 / (k + pos)
    return ranked(scores)
