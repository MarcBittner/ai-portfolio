"""Embeddings from a small model that ships inside its Python package, so nothing is downloaded."""

from functools import lru_cache
from pathlib import Path

import numpy as np
import wordllama

MODEL_NAME = "WordLlama l2_supercat, 256 dimensions"


@lru_cache(maxsize=1)
def model() -> "wordllama.WordLlamaInference":
    return wordllama.WordLlama.load(cache_dir=Path(wordllama.__file__).parent, disable_download=True)


@lru_cache(maxsize=2000)
def vector(text: str) -> str:
    """The vector in pgvector's text form."""
    # Text with no tokens has no direction; zeros keep the database from being handed NaN.
    values = np.nan_to_num(model().embed(text, norm=True)[0])
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


@lru_cache(maxsize=2000)
def _token_vectors(text: str) -> np.ndarray:
    ids = model().tokenizer.encode(text.lower(), add_special_tokens=False).ids
    rows = model().embedding[np.clip(ids, 0, len(model().embedding) - 1)]
    return rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-9)


def word_by_word_score(question: str, passage: str) -> float:
    """Late interaction: each question token takes its closest passage token; the mean is the score."""
    q, p = _token_vectors(question), _token_vectors(passage)
    if not len(q) or not len(p):
        return 0.0
    return float((q @ p.T).max(axis=1).mean())
