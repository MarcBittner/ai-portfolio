import hashlib
import math

from ragbench import llm
from ragbench.text import content_tokens, tokens

EMBEDDERS = ("hash", "hashchar", "ollama", "openrouter")
OFFLINE_EMBEDDERS = ("hash", "hashchar")
DIM = 256


def _bucket(feature: str, seed: int) -> tuple[int, float]:
    h = hashlib.blake2b(feature.encode(), digest_size=8,
                        key=seed.to_bytes(8, "big")).digest()
    n = int.from_bytes(h, "big")
    return n % DIM, 1.0 if (n >> 40) & 1 else -1.0


def _normalise(v: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in v))
    return [x / norm for x in v] if norm else v


def hash_embed(text: str, kind: str = "hash", seed: int = 0) -> list[float]:
    vec = [0.0] * DIM
    if kind == "hashchar":
        flat = " ".join(tokens(text))
        feats = [flat[i:i + 3] for i in range(max(1, len(flat) - 2))]
    else:
        toks = content_tokens(text)
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:], strict=False)]
    for f in feats:
        idx, sign = _bucket(f, seed)
        vec[idx] += sign
    return _normalise(vec)


def embed_batch(kind: str, texts: list[str],
                seed: int = 0) -> tuple[list[list[float]], str]:
    """Return vectors and the embedder actually used (real models fall back to hash)."""
    if kind in OFFLINE_EMBEDDERS:
        return [hash_embed(t, kind, seed) for t in texts], kind
    vecs = llm.embed_texts(kind, texts)
    if vecs is None:
        return [hash_embed(t, "hash", seed) for t in texts], "hash"
    return [_normalise(v) for v in vecs], kind


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))
