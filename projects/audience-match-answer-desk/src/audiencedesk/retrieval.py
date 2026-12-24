"""Chunking, keyword (BM25) and small-vector (TF-IDF + SVD) search, fused, plus the offline score.
It stands in for Cortex Search, which needs a Snowflake account."""
from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache

import numpy as np

from .library import DOCS, QUESTIONS

CHUNKINGS = {"section": "One chunk per section", "window": "Fixed 30 words, 8 overlap",
             "document": "Whole document"}
METHODS = {"hybrid": "Hybrid (keyword + vector)", "keyword": "Keyword (BM25)", "vector": "Vector (TF-IDF + SVD)"}
STOP = set("a an and are as at be been by can could do does for from had has have how i in is it its may must "
           "no not of on one or our should so than that the their them then there they this to us was we what when "
           "where which who will with would you your".split())


def words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower().replace("_", " ")):
        if w not in STOP:
            for end in ("ing", "ed", "s"):
                if w.endswith(end) and len(w) - len(end) >= 3:
                    w = w[: -len(end)]
                    break
            out.append(w)
    return out


def chunks(chunking: str) -> list[dict]:
    out = []
    for doc, title, readers, sections in DOCS:
        if chunking == "section":
            out += [{"doc": doc, "title": title, "readers": readers, "answers": [f"{doc}/{h}"], "heading": h,
                     "text": body} for h, body in sections]
            continue
        tagged = [(w, f"{doc}/{h}") for h, body in sections for w in body.split()]
        size, step = (len(tagged), len(tagged)) if chunking == "document" else (30, 22)
        for start in range(0, max(len(tagged) - (size - step), 1), step):
            part = tagged[start:start + size]
            counts = Counter(tag for _, tag in part)
            out.append({"doc": doc, "title": title, "readers": readers, "heading": "",
                        # A window answers a question only if it holds most of that section.
                        "answers": [t for t, n in counts.items()
                                    if n >= 0.6 * sum(1 for _, x in tagged if x == t)],
                        "text": " ".join(w for w, _ in part)})
    return out


class Index:
    def __init__(self, items: list[dict]):
        self.items = items
        docs = [words(f"{c['title']} {c['heading']} {c['text']}") for c in items]
        self.tf = [Counter(d) for d in docs]
        self.lengths = [len(d) for d in docs]
        self.average = sum(self.lengths) / len(docs)
        df = Counter(w for d in self.tf for w in d)
        self.idf = {w: math.log(1 + (len(docs) - n + 0.5) / (n + 0.5)) for w, n in df.items()}
        self.vocabulary = {w: i for i, w in enumerate(sorted(df))}
        matrix = np.array([self._vector(d) for d in self.tf])
        _, _, vt = np.linalg.svd(matrix, full_matrices=False)
        self.basis = vt[:min(12, len(vt))]
        self.vectors = self._unit(matrix @ self.basis.T)

    def _vector(self, counts: Counter) -> np.ndarray:
        v = np.zeros(len(self.vocabulary))
        for w, n in counts.items():
            if w in self.vocabulary:
                v[self.vocabulary[w]] = (1 + math.log(n)) * self.idf[w]
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    @staticmethod
    def _unit(m: np.ndarray) -> np.ndarray:
        norm = np.linalg.norm(m, axis=-1, keepdims=True)
        return m / np.where(norm == 0, 1, norm)

    def keyword(self, q: list[str]) -> list[float]:
        out = []
        for tf, length in zip(self.tf, self.lengths, strict=True):
            out.append(sum(self.idf[w] * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * length / self.average))
                           for w in set(q) if w in tf))
        return out

    def search(self, question: str, method: str, audience: str) -> list[dict]:
        q = words(question)
        allowed = [i for i, c in enumerate(self.items) if audience == "agency" or c["readers"] == "client"]
        key = self.keyword(q)
        vec = (self.vectors @ self._unit(self.basis @ self._vector(Counter(q)))).tolist()

        def ranked(scores: list[float]) -> list[int]:
            return sorted((i for i in allowed if scores[i] > 1e-9), key=lambda i: (-scores[i], i))

        if method == "keyword":
            order = ranked(key)
            scores = dict((i, key[i]) for i in order)
        elif method == "vector":
            order = ranked(vec)
            scores = dict((i, vec[i]) for i in order)
        else:
            scores = Counter()
            for lst in (ranked(key), ranked(vec)):
                for rank, i in enumerate(lst):
                    scores[i] += 1 / (10 + rank)
            order = sorted(scores, key=lambda i: (-scores[i], i))
        return [{**self.items[i], "score": round(float(scores[i]), 3), "keyword": round(key[i], 2)} for i in order]


@lru_cache(maxsize=3)
def index(chunking: str) -> Index:
    return Index(chunks(chunking))


def supported(hits: list[dict], question: str) -> bool:
    """False when the best passage shares too little with the question to answer it."""
    q = set(words(question))
    if not q or not hits:
        return False
    text = set(words(" ".join(f"{h['title']} {h['heading']} {h['text']}" for h in hits[:3])))
    return len(q & text) / len(q) >= 0.3 and len(q & text) >= min(2, len(q))


@lru_cache(maxsize=1)
def scoreboard() -> list[dict]:
    rows = []
    for chunking in CHUNKINGS:
        for method in METHODS:
            first = top3 = 0
            mrr = size = 0.0
            for question, wanted in QUESTIONS:
                hits = index(chunking).search(question, method, "agency")
                rank = next((n for n, h in enumerate(hits, 1) if wanted in h["answers"]), None)
                first += rank == 1
                top3 += bool(rank and rank <= 3)
                mrr += 1 / rank if rank else 0
                size += sum(len(h["text"].split()) for h in hits[:3])
            n = len(QUESTIONS)
            rows.append({"chunking": chunking, "method": method, "first": round(first / n, 2),
                         "top3": round(top3 / n, 2), "mrr": round(mrr / n, 2), "words": round(size / n),
                         "questions": n})
    return rows
