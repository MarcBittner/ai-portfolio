import os
from functools import lru_cache

import numpy as np

MODEL = "minishlab/potion-base-8M"


@lru_cache(maxsize=1)
def model():
    from model2vec import StaticModel

    return StaticModel.from_pretrained(os.environ.get("EMBEDDING_MODEL_DIR") or MODEL)


def embed(texts: list[str]) -> np.ndarray:
    vectors = np.asarray(model().encode(texts), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms == 0, 1, norms)
