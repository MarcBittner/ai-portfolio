from __future__ import annotations

import math
import re
from collections import Counter

_TOKEN = re.compile(r"[a-z0-9_.\-]+")


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokens(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(docs)) if docs else 0.0
        df: Counter[str] = Counter()
        for c in self.tf:
            df.update(c.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query: str, i: int) -> float:
        total = 0.0
        for t in set(tokens(query)):
            f = self.tf[i].get(t, 0)
            if not f:
                continue
            denom = f + self.k1 * (1 - self.b + self.b * self.len[i] / (self.avg or 1))
            total += self.idf[t] * f * (self.k1 + 1) / denom
        return total

    def top(self, query: str, k: int = 3) -> list[tuple[int, float]]:
        ranked = sorted(((i, self.score(query, i)) for i in range(len(self.tf))), key=lambda p: -p[1])
        return [(i, round(s, 3)) for i, s in ranked[:k] if s > 0]
