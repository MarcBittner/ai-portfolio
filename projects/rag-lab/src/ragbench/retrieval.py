import math
from collections import Counter
from dataclasses import dataclass, field

from ragbench.chunking import Chunk
from ragbench.embed import cosine, embed_batch
from ragbench.text import content_tokens

RETRIEVALS = ("dense", "bm25", "hybrid")
RRF_K = 60


@dataclass
class Index:
    chunks: list[Chunk]
    embedder_used: str
    seed: int
    vecs: list[list[float]]
    tf: list[Counter] = field(default_factory=list)
    df: Counter = field(default_factory=Counter)
    lens: list[int] = field(default_factory=list)
    avg_len: float = 0.0
    embed_tokens: int = 0


def build_index(chunks: list[Chunk], embedder: str, seed: int) -> Index:
    vecs, used = embed_batch(embedder, [c.text for c in chunks], seed)
    idx = Index(chunks, used, seed, vecs)
    for c in chunks:
        toks = content_tokens(c.text)
        idx.tf.append(Counter(toks))
        idx.lens.append(len(toks))
        idx.df.update(set(toks))
    idx.avg_len = sum(idx.lens) / max(1, len(idx.lens))
    idx.embed_tokens = sum(len(c.text.split()) for c in chunks)
    return idx


def _bm25(idx: Index, query: str, k1: float = 1.5, b: float = 0.75) -> list[float]:
    n = len(idx.chunks)
    qt = content_tokens(query)
    scores = [0.0] * n
    for t in set(qt):
        df = idx.df.get(t, 0)
        if not df:
            continue
        idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
        for i in range(n):
            f = idx.tf[i].get(t, 0)
            if f:
                denom = f + k1 * (1 - b + b * idx.lens[i] / (idx.avg_len or 1))
                scores[i] += idf * f * (k1 + 1) / denom
    return scores


def _dense(idx: Index, query: str) -> list[float]:
    qv, _ = embed_batch(idx.embedder_used, [query], idx.seed)
    return [cosine(qv[0], v) for v in idx.vecs]


def _ranked(scores: list[float]) -> list[int]:
    return sorted(range(len(scores)), key=lambda i: (-scores[i], i))


def retrieve(idx: Index, query: str, method: str, depth: int) -> list[tuple[int, float]]:
    if method == "dense":
        s = _dense(idx, query)
    elif method == "bm25":
        s = _bm25(idx, query)
    elif method == "hybrid":
        d, bm = _dense(idx, query), _bm25(idx, query)
        s = [0.0] * len(d)
        for ranking in (_ranked(d), _ranked(bm)):
            for rank, i in enumerate(ranking):
                s[i] += 1.0 / (RRF_K + rank + 1)
    else:
        raise ValueError(f"unknown retrieval: {method}")
    return [(i, s[i]) for i in _ranked(s)[:depth]]
