"""Offline text embedder: signed feature hashing of unigrams and bigrams, idf-weighted."""

from __future__ import annotations

import re
import zlib
from collections import Counter
from math import log

import numpy as np

DIM = 256
_TOKEN = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def features(text: str) -> list[str]:
    t = tokens(text)
    return t + [f"{a}_{b}" for a, b in zip(t, t[1:], strict=False)]


def _slot(feature: str) -> tuple[int, float]:
    h = zlib.crc32(feature.encode())
    return h % DIM, 1.0 if (h >> 16) & 1 else -1.0


class Embedder:
    def __init__(self, texts: list[str]):
        df: Counter[str] = Counter()
        for t in texts:
            df.update(set(features(t)))
        n = len(texts)
        self.idf = {f: log((1 + n) / (1 + c)) + 1.0 for f, c in df.items()}
        self.default_idf = log(1 + n) + 1.0

    def one(self, text: str) -> np.ndarray:
        v = np.zeros(DIM, dtype=np.float32)
        for f, c in Counter(features(text)).items():
            i, sign = _slot(f)
            v[i] += sign * (1 + log(c)) * self.idf.get(f, self.default_idf)
        n = float(np.linalg.norm(v))
        return v / n if n else v

    def many(self, texts: list[str]) -> np.ndarray:
        return np.stack([self.one(t) for t in texts]) if texts else np.zeros((0, DIM), np.float32)
