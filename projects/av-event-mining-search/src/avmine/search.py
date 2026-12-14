"""Hybrid retrieval: BM25, a concept-normalised hashed vector, and reciprocal-rank fusion."""

from __future__ import annotations

import re
import zlib
from collections import Counter
from math import log

import numpy as np

from avmine.corpus import FIELDS, Clip

DIM = 256
VECTOR_WEIGHT = 2.0
_TOK = re.compile(r"[a-z0-9]+")
STOP = {"the", "a", "an", "in", "on", "at", "of", "by", "our", "us", "to", "into", "is", "and", "near", "after", "during", "across", "ahead", "front", "path", "lane", "ego", "vehicle", "person", "mid"}


def tokens(text: str) -> list[str]:
    return [t for t in _TOK.findall(text.lower()) if t not in STOP]


def _concepts() -> dict[str, str]:
    """Stand-in for a learned multimodal embedding: every paraphrase word maps to its concept."""
    m: dict[str, str] = {}
    extra = {"jaywalking": "crossing", "darting": "crossing", "merging": "cut_in", "sudden": "hard_brake",
             "slams": "hard_brake", "brakes": "hard_brake", "downpour": "rain", "mist": "fog",
             "twilight": "dusk", "sunset": "dusk", "midday": "day", "daylight": "day", "afternoon": "day",
             "dark": "night", "interstate": "highway", "freeway": "highway", "junction": "intersection",
             "city": "intersection", "urban": "intersection", "country": "rural", "bike": "cyclist",
             "bicyclist": "cyclist", "motorbike": "motorcycle", "scooter": "motorcycle", "lorry": "truck",
             "trailer": "truck", "rig": "truck", "semi": "truck", "big": "", "heavy": "", "wildlife": "animal",
             "deer": "animal", "dog": "animal", "stray": "", "walker": "pedestrian", "foot": "pedestrian",
             "flagger": "worker", "crew": "worker", "construction": "work_zone", "works": "work_zone",
             "road": "", "street": "", "stopped": "stopped", "parked": "stopped", "blocks": "stopped",
             "stops": "hard_brake", "stop": "hard_brake", "turning": "left_turn", "turns": "left_turn",
             "left": "left_turn", "cuts": "cut_in", "cut": "cut_in", "swerves": "cut_in", "abruptly": "",
             "stands": "stopped", "stepping": "crossing", "steps": "crossing", "crosses": "crossing",
             "crossing": "crossing", "wet": "rain", "storm": "rain", "rainstorm": "rain", "haze": "fog",
             "thick": "", "dense": "", "low": "", "visibility": "fog", "blowing": "", "fair": "clear",
             "dry": "clear", "sun": "clear", "sky": "clear", "skies": "clear", "pavement": ""}
    for field, table in FIELDS.items():
        for key, phrases in table.items():
            m[key] = key
            for ph in phrases:
                for w in tokens(ph):
                    if w not in extra:
                        m.setdefault(w, key)
    m.update({k: v for k, v in extra.items()})
    return m


CONCEPT = _concepts()


def concept_tokens(text: str) -> list[str]:
    out = []
    for t in tokens(text):
        c = CONCEPT.get(t, t)
        if c:
            out.append(c)
    return out


def _slot(f: str) -> tuple[int, float]:
    h = zlib.crc32(f.encode())
    return h % DIM, 1.0 if (h >> 16) & 1 else -1.0


def embed(text: str) -> np.ndarray:
    v = np.zeros(DIM, dtype=np.float32)
    for f, c in Counter(concept_tokens(text)).items():
        i, s = _slot(f)
        v[i] += s * (1 + log(c))
    n = float(np.linalg.norm(v))
    return v / n if n else v


class Index:
    def __init__(self, clips: tuple[Clip, ...]):
        self.clips = clips
        self.vecs = np.stack([embed(c.text) for c in clips])
        self.docs = [tokens(c.text) for c in clips]
        df: Counter[str] = Counter()
        for d in self.docs:
            df.update(set(d))
        n = len(clips)
        self.idf = {t: log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.avg = sum(map(len, self.docs)) / n
        self.tf = [Counter(d) for d in self.docs]

    def bm25(self, q: str, k1: float = 1.5, b: float = 0.75) -> np.ndarray:
        qt = tokens(q)
        s = np.zeros(len(self.clips), dtype=np.float32)
        for i, (tf, d) in enumerate(zip(self.tf, self.docs, strict=True)):
            for t in qt:
                f = tf.get(t, 0)
                if f:
                    s[i] += self.idf[t] * f * (k1 + 1) / (f + k1 * (1 - b + b * len(d) / self.avg))
        return s

    def vector(self, q: str) -> np.ndarray:
        return self.vecs @ embed(q)

    def rank(self, q: str, mode: str, k: int = 10, weather: str | None = None) -> list[tuple[int, float]]:
        if mode == "bm25":
            s = self.bm25(q)
        elif mode == "vector":
            s = self.vector(q)
        elif mode == "hybrid":
            s = np.zeros(len(self.clips), dtype=np.float32)
            for w, part in ((1.0, self.bm25(q)), (VECTOR_WEIGHT, self.vector(q))):
                order = np.argsort(-part, kind="stable")
                for r, i in enumerate(order[:100]):
                    if part[i] > 0:
                        s[i] += w / (60 + r + 1)
        else:
            raise ValueError(mode)
        order = [int(i) for i in np.argsort(-s, kind="stable") if s[i] > 0]
        if weather:
            order = [i for i in order if self.clips[i].attrs["weather"] == weather]
        return [(i, float(s[i])) for i in order[:k]]
