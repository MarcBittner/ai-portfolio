"""Two baseline prototypes: a hand-written rule list and a classifier learned from labelled cases."""

from __future__ import annotations

import math
from collections import Counter

from .data import vocab


def tokens(text: str) -> list[str]:
    return text.lower().split()


class Rules:
    """First match wins, in class order. The keyword lists are deliberately the short list a person writes on day one."""

    name = "A: keyword rules"

    def __init__(self, domain: str):
        self.rules = [(c, set(w[:3])) for c, w in vocab(domain).items()]

    def predict(self, text: str) -> str:
        toks = set(tokens(text))
        for label, words in self.rules:
            if toks & words:
                return label
        return self.rules[-1][0]


class NaiveBayes:
    name = "B: learned classifier"

    def __init__(self, train: list[dict]):
        self.prior = Counter(r["label"] for r in train)
        self.counts: dict[str, Counter] = {c: Counter() for c in self.prior}
        for r in train:
            self.counts[r["label"]].update(tokens(r["text"]))
        self.vocab = {t for c in self.counts.values() for t in c}
        self.total = sum(self.prior.values())

    def predict(self, text: str) -> str:
        toks = tokens(text)
        best, best_lp = "", -math.inf
        for label, cnt in self.counts.items():
            denom = sum(cnt.values()) + len(self.vocab) + 1
            lp = math.log(self.prior[label] / self.total) + sum(
                math.log((cnt[t] + 1) / denom) for t in toks
            )
            if lp > best_lp:
                best, best_lp = label, lp
        return best
