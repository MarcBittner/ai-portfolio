"""Concept-normalised hashed text embedding, a stand-in for a trained multimodal encoder."""

from __future__ import annotations

import re
import zlib
from collections import Counter
from math import log

import numpy as np

from drivedata.corpus import FIELDS

DIM = 256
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
    for table in FIELDS.values():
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
