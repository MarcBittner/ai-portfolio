"""A small multinomial naive Bayes intent classifier. Its probability is the router's confidence."""

import math
import re
from collections import Counter
from itertools import pairwise

from .data import CANDIDATES, INTENTS, TRAIN

STOP = {"a", "an", "the", "to", "of", "my", "me", "i", "is", "are", "and", "on", "for", "please", "you", "your"}


def tokens(text: str) -> list[str]:
    words = [w for w in re.findall(r"[a-z]+", text.lower().replace("'s", " is")) if w not in STOP]
    words = [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words]
    return words + [f"{a}_{b}" for a, b in pairwise(words)]


class Classifier:
    def __init__(self, version: str = "v1"):
        self.counts = {i: Counter() for i in INTENTS}
        for source in [TRAIN] + ([CANDIDATES[version]] if version != "v1" else []):
            for intent, texts in source.items():
                for text in texts:
                    self.counts[intent].update(tokens(text))
        self.vocab = {t for c in self.counts.values() for t in c}

    def predict(self, text: str) -> tuple[str, float]:
        seen = [t for t in tokens(text) if t in self.vocab]
        if not seen:
            return "account_question", round(1 / len(INTENTS), 3)
        scores = {}
        for intent, counts in self.counts.items():
            total = sum(counts.values()) + 0.3 * len(self.vocab)
            scores[intent] = sum(math.log((counts[t] + 0.3) / total) for t in seen)
        top = max(scores.values())
        probs = {i: math.exp(s - top) for i, s in scores.items()}
        best = max(probs, key=probs.get)
        # One or two known words is thin evidence however lopsided the odds look.
        unigrams = sum("_" not in t for t in seen)
        damp = min(1.0, 0.25 + 0.25 * unigrams)
        return best, round(probs[best] / sum(probs.values()) * damp, 3)
