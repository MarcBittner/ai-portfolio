import math
import re
from collections import Counter


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokens(d)) for d in docs]
        self.avg = sum(sum(c.values()) for c in self.tf) / len(docs)
        df = Counter(t for c in self.tf for t in c)
        self.idf = {t: math.log(1 + (len(docs) - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query: str, i: int) -> float:
        c = self.tf[i]
        norm = self.k1 * (1 - self.b + self.b * sum(c.values()) / self.avg)
        return sum(self.idf[t] * c[t] * (self.k1 + 1) / (c[t] + norm) for t in set(tokens(query)) if t in c)
