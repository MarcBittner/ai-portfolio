"""BM25 as Lucene's documentation gives it, with exact document lengths."""

import math
from collections import Counter


class Field:
    def __init__(self, docs):
        self.freq = {pid: Counter(w) for pid, w in docs.items()}
        self.length = {pid: len(w) for pid, w in docs.items()}
        self.average = sum(self.length.values()) / len(docs)
        self.holding = Counter(w for f in self.freq.values() for w in f)

    def score(self, word, k1, b):
        """Score of one word for every product that has it."""
        n = self.holding.get(word)
        if not n:
            return {}
        idf = math.log(1 + (len(self.freq) - n + 0.5) / (n + 0.5))
        out = {}
        for pid, freq in self.freq.items():
            tf = freq.get(word)
            if tf:
                out[pid] = idf * tf / (tf + k1 * (1 - b + b * self.length[pid] / self.average))
        return out
