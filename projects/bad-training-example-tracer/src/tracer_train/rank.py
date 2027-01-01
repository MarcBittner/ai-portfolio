"""The two other ways teams pick suspects, and how any score becomes an order."""

import numpy as np
from rank_bm25 import BM25Okapi

from . import data


def closest_text(train, failed) -> np.ndarray:
    """Mean BM25 score of each training example against the failed requests."""
    index = BM25Okapi([data.tokens(e.text) for e in train])
    return np.mean([index.get_scores(data.tokens(e.text)) for e in failed], axis=0)


def worst_first(score) -> list[int]:
    return [int(i) for i in np.argsort(-np.asarray(score), kind="stable")]
