import json
import math
from collections import Counter
from functools import lru_cache
from pathlib import Path

from llmtrace.text import content_tokens

DATA = Path(__file__).parent / "data" / "corpus.json"


@lru_cache(maxsize=1)
def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def docs() -> dict[str, dict]:
    return {d["id"]: d for d in load()["docs"]}


def questions() -> list[dict]:
    return load()["questions"]


@lru_cache(maxsize=1)
def _index() -> tuple[dict[str, Counter], dict[str, int], float]:
    tf = {d["id"]: Counter(content_tokens(d["title"] + " " + d["text"]))
          for d in load()["docs"]}
    df: dict[str, int] = {}
    for c in tf.values():
        for t in c:
            df[t] = df.get(t, 0) + 1
    avg = sum(sum(c.values()) for c in tf.values()) / len(tf)
    return tf, df, avg


def bm25(query: str, k: int, k1: float = 1.5, b: float = 0.75) -> list[tuple[str, float]]:
    tf, df, avg = _index()
    n = len(tf)
    q = content_tokens(query)
    out = []
    for did, c in tf.items():
        dl = sum(c.values())
        s = 0.0
        for t in q:
            if t in c:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * c[t] * (k1 + 1) / (c[t] + k1 * (1 - b + b * dl / avg))
        out.append((did, round(s, 6)))
    out.sort(key=lambda x: (-x[1], x[0]))
    return out[:k]
