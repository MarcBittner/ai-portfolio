"""Finds which asset a plain-language question is about. Uses an open embedding model on CPU when installed,
otherwise hashed word and trigram vectors; the active backend is always reported."""

from __future__ import annotations

import hashlib
import math
import os
import re
from functools import lru_cache

MODEL = "BAAI/bge-small-en-v1.5"
STOP = frozenset("""a an the of on in to for and or is are be it its what which who that this these if we our do does how
depends depend dependency breaks break broken goes down fails fail happens happen rely relies system thing
should would could with by from at about us my""".split())  # noqa: SIM905


def tokens(text: str) -> list[str]:
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def _hashed(text: str) -> list[float]:
    vec = [0.0] * 1024
    for w in tokens(text):
        grams = [w] * 3 + [f"#{w}#"[i:i + 3] for i in range(len(w))]
        for g in grams:
            vec[int.from_bytes(hashlib.blake2b(g.encode(), digest_size=4).digest(), "big") % 1024] += 1.0
    return vec


@lru_cache(maxsize=1)
def _model():
    if os.environ.get("EMBEDDINGS") == "hashed":
        return None
    try:
        from fastembed import TextEmbedding
        return TextEmbedding(MODEL, cache_dir=os.environ.get("MODEL_DIR") or None)
    except Exception:  # not installed or no model files
        return None


def backend() -> str:
    return f"{MODEL} (CPU)" if _model() else "hashed word and trigram vectors"


def _unit(v) -> list[float]:
    norm = math.sqrt(math.fsum(float(x) * float(x) for x in v)) or 1.0
    return [float(x) / norm for x in v]


@lru_cache(maxsize=2048)
def vector(text: str) -> tuple[float, ...]:
    model = _model()
    raw = next(iter(model.embed([text]))) if model else _hashed(text)
    return tuple(_unit(raw))


def similarity(a: str, b: str) -> float:
    return math.fsum(x * y for x, y in zip(vector(a), vector(b), strict=True))


def thresholds() -> tuple[float, float]:
    """(minimum score to answer, score above which two same-kind systems count as overlapping)."""
    return (0.62, 0.84) if _model() else (0.17, 0.55)


def rank(question: str, docs: dict[str, str]) -> list[tuple[str, float]]:
    q = " ".join(tokens(question)) or question
    words = set(tokens(question))
    out = []
    for key, text in docs.items():
        name = set(tokens(text.split(":")[0]))
        bonus = 0.15 * len(words & name) / len(name) if name else 0.0
        if re.search(rf"(?<![\w-]){re.escape(key.lower())}(?![\w-])", question.lower()):
            bonus = 1.0
        out.append((key, similarity(q, text) + bonus))
    return sorted(out, key=lambda kv: (-kv[1], kv[0]))
