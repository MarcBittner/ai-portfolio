"""Multinomial naive Bayes, trained from scratch each time."""

import re
from collections import Counter
from math import log


def majority(labels):
    label, times = Counter(labels).most_common(1)[0]
    return label if times >= 2 else None


def features(text):
    """Words, pairs of words, and the words of the last sentence once more."""
    words = re.findall(r"[a-z0-9']+", text.lower())
    sentences = [s for s in re.split(r"[.!?]+", text.lower()) if s.strip()]
    last = re.findall(r"[a-z0-9']+", sentences[-1]) if sentences else []
    return words + [f"{a} {b}" for a, b in zip(words, words[1:])] + [f"last:{w}" for w in last]


class NaiveBayes:
    def __init__(self, texts, labels, smoothing=1.0):
        self.counts, self.messages = {}, Counter(labels)
        for text, label in zip(texts, labels):
            self.counts.setdefault(label, Counter()).update(features(text))
        vocabulary = set().union(*self.counts.values())
        total = len(labels)
        self.prior = {c: log(n / total) for c, n in self.messages.items()}
        self.seen = vocabulary
        self.weight = {}
        for c, counts in self.counts.items():
            size = sum(counts.values()) + smoothing * len(vocabulary)
            self.weight[c] = ({f: log((n + smoothing) / size) for f, n in counts.items()},
                              log(smoothing / size))

    def predict(self, text):
        known = [f for f in features(text) if f in self.seen]

        def score(c):
            weights, never = self.weight[c]
            return self.prior[c] + sum(weights.get(f, never) for f in known)

        return max(sorted(self.prior), key=score)
