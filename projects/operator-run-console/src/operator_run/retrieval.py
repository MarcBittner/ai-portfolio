"""BM25 over the policy handbook, no dependencies."""

from __future__ import annotations

import math
import re
from collections import Counter

from .data import POLICY

STOP = {"the", "a", "of", "to", "and", "is", "in", "an", "or", "for", "it", "that", "on", "by",
        "be", "as", "at", "with", "any", "than", "this", "are", "was", "has", "have"}


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z]+", text.lower()) if t not in STOP]


class Index:
    def __init__(self, docs=POLICY) -> None:
        self.docs = [(pid, title, text, tokens(f"{title} {text}")) for pid, title, text in docs]
        self.avg = sum(len(d[3]) for d in self.docs) / len(self.docs)
        df: Counter[str] = Counter()
        for d in self.docs:
            df.update(set(d[3]))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def search(self, query: str, k: int = 3) -> list[dict]:
        q = tokens(query)
        out = []
        for pid, title, text, toks in self.docs:
            tf = Counter(toks)
            score = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    norm = 0.25 + 0.75 * len(toks) / self.avg
                    score += self.idf[t] * f * 2.2 / (f + 1.2 * norm)
            if score > 0:
                out.append({"id": pid, "title": title, "text": text, "score": round(score, 3)})
        out.sort(key=lambda r: (-r["score"], r["id"]))
        return out[:k]
