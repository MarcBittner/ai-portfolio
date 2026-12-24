"""Finds evaluation prompts that are near copies of a training prompt.

Two prompts are near copies when their character 5-grams have a Jaccard similarity of 0.8 or more.
Comparing every pair is too slow for large files, so only pairs that share a rare gram are compared:
at this threshold a pair that shares none of each side's rarest fifth cannot qualify.
"""

import math
import re
from collections import Counter

import numpy as np

GRAM = 5
SEEN_AT = 0.8
# Bounds the work on files made of thousands of almost identical lines.
MOST_CANDIDATES = 200


def _grams(text):
    text = re.sub(r"\s+", " ", text.lower()).strip()[:600]
    if not text:
        return np.empty(0, np.int64)
    grams = {hash(text[i:i + GRAM]) for i in range(max(1, len(text) - GRAM + 1))}
    out = np.fromiter(grams, np.int64, len(grams))
    out.sort()
    return out


def near_copies(texts: list[str], training: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """For each text, the similarity and position of a training prompt it nearly copies, else 0 and -1."""
    best, where = np.zeros(len(texts)), np.full(len(texts), -1)
    first: dict[str, int] = {}
    for position, line in enumerate(training):
        first.setdefault(line, position)
    positions = list(first.values())
    docs = [_grams(training[p]) for p in positions]
    if not texts or not docs:
        return best, where
    known, counts = np.unique(np.concatenate(docs), return_counts=True)

    def rarest(grams):
        at = np.minimum(np.searchsorted(known, grams), max(len(known) - 1, 0))
        frequency = np.where(known[at] == grams, counts[at], 0) if len(known) else np.zeros(len(grams))
        length = len(grams) - math.ceil(SEEN_AT * len(grams) - 1e-9) + 1
        return grams[np.argsort(frequency, kind="stable")[:length]].tolist()

    index: dict[int, list[int]] = {}
    for number, grams in enumerate(docs):
        for gram in rarest(grams):
            index.setdefault(gram, []).append(number)

    cache: dict[str, tuple[float, int]] = {}
    for row, text in enumerate(texts):
        if text not in cache:
            cache[text] = 0.0, -1
            grams = _grams(text)
            shared = Counter()
            for gram in rarest(grams):
                shared.update(index.get(gram, ()))
            for number, _ in shared.most_common(MOST_CANDIDATES):
                other = docs[number]
                if not SEEN_AT * len(grams) <= len(other) <= len(grams) / SEEN_AT:
                    continue
                both = len(np.intersect1d(grams, other, assume_unique=True))
                similarity = both / (len(grams) + len(other) - both)
                if similarity >= SEEN_AT:
                    cache[text] = similarity, positions[number]
                    break
        best[row], where[row] = cache[text]
    return best, where
