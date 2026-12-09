"""Hybrid ranker: field-weighted BM25 plus corpus-trained LSA embeddings."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, fields

import numpy as np

from searchgate.data import CATEGORIES, Product

SYNONYMS = {alt: noun for noun, alt, _ in CATEGORIES.values()}


@dataclass(frozen=True)
class Config:
    sku_boost: float = 4.0
    title_boost: float = 2.0
    desc_boost: float = 1.0
    split_part_numbers: bool = False
    synonyms: bool = False
    vector_weight: float = 0.25
    embedding_dim: int = 64

    def to_dict(self) -> dict:
        return asdict(self)


# a change under review may only touch these
KNOBS = {f.name for f in fields(Config)}
BOUNDS = {"sku_boost": (0.0, 10.0), "title_boost": (0.0, 10.0), "desc_boost": (0.0, 10.0),
          "vector_weight": (0.0, 1.0), "embedding_dim": (8, 1536)}


def apply(base: Config, patch: dict) -> Config:
    values = base.to_dict()
    for k, v in patch.items():
        if k not in KNOBS:
            continue
        if isinstance(values[k], bool):
            if not isinstance(v, bool):
                raise ValueError(f"{k} must be true or false")
        else:
            if isinstance(v, bool) or not isinstance(v, int | float):
                raise ValueError(f"{k} must be a number")
            lo, hi = BOUNDS[k]
            if not lo <= v <= hi:
                raise ValueError(f"{k} must be between {lo} and {hi}")
            v = type(values[k])(v)
        values[k] = v
    return Config(**values)


def tokens(text: str, split: bool) -> list[str]:
    pattern = r"[a-z]+|[0-9]+" if split else r"[a-z0-9]+(?:-[a-z0-9]+)*"
    return re.findall(pattern, text.lower())


def _grams(word: str) -> list[str]:
    w = f"^{word}$"
    return [w[i:i + 3] for i in range(len(w) - 2)]


class Index:
    def __init__(self, products: list[Product], cfg: Config) -> None:
        self.products, self.cfg = products, cfg
        split = cfg.split_part_numbers
        self.fields = {
            name: [Counter(tokens(getattr(p, name), split)) for p in products]
            for name in ("sku", "title", "description")
        }
        n = len(products)
        df: Counter = Counter()
        for i in range(n):
            df.update(set().union(*(self.fields[f][i] for f in self.fields)))
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.avg = {f: sum(sum(c.values()) for c in docs) / n for f, docs in self.fields.items()}

        # LSA over words and character trigrams, so near-spellings land near each other
        feats = [self._features(f"{p.title} {p.description}") for p in products]
        self.vocab = {t: i for i, t in enumerate(sorted(set().union(*feats)))}
        matrix = np.array([self._tfidf_row(f) for f in feats])
        fdf = (matrix > 0).sum(axis=0)
        self.fidf = np.log((n + 1) / (fdf + 1)) + 1
        matrix = matrix * self.fidf
        _, _, vt = np.linalg.svd(matrix, full_matrices=False)
        self.proj = vt[: min(cfg.embedding_dim, vt.shape[0])]
        self.vectors = self._unit(matrix @ self.proj.T)

    def _features(self, text: str) -> Counter:
        words = re.findall(r"[a-z]+", text.lower())
        return Counter(words + [g for w in words for g in _grams(w)])

    def _tfidf_row(self, feats: Counter) -> np.ndarray:
        row = np.zeros(len(self.vocab))
        for t, c in feats.items():
            if t in self.vocab:
                row[self.vocab[t]] = 1 + math.log(c)
        return row

    @staticmethod
    def _unit(m: np.ndarray) -> np.ndarray:
        return m / np.maximum(np.linalg.norm(m, axis=-1, keepdims=True), 1e-9)

    def expand(self, query: str) -> str:
        if not self.cfg.synonyms:
            return query
        extra = [noun for alt, noun in SYNONYMS.items() if alt in query.lower()]
        return " ".join([query, *extra])

    def _bm25(self, terms: list[str]) -> np.ndarray:
        boosts = {"sku": self.cfg.sku_boost, "title": self.cfg.title_boost,
                  "description": self.cfg.desc_boost}
        scores = np.zeros(len(self.products))
        for fname, boost in boosts.items():
            for i, tf in enumerate(self.fields[fname]):
                length = sum(tf.values())
                for t in terms:
                    f = tf.get(t, 0)
                    if f:
                        norm = f + 1.2 * (0.25 + 0.75 * length / self.avg[fname])
                        scores[i] += boost * self.idf[t] * f * 2.2 / norm
        return scores

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        q = self.expand(query)
        lexical = self._bm25(tokens(q, self.cfg.split_part_numbers))
        if lexical.max() > 0:
            lexical = lexical / lexical.max()
        vec = self._unit((self._tfidf_row(self._features(q)) * self.fidf) @ self.proj.T)
        semantic = np.clip(self.vectors @ vec, 0, None)
        w = self.cfg.vector_weight
        scores = (1 - w) * lexical + w * semantic
        order = np.argsort(-scores, kind="stable")[:k]
        return [(self.products[i].id, round(float(scores[i]), 4)) for i in order if scores[i] > 0]
