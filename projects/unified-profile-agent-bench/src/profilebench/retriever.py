"""BM25 search over article chunks (one chunk per paragraph)."""
import math
import re
from collections import Counter

from .data import ARTICLES

STOP = {"a", "an", "and", "are", "as", "at", "be", "been", "by", "can", "do", "does", "for", "from", "how", "i", "if", "in", "is", "it", "its", "my", "of", "on", "or", "so", "the", "this", "to", "was", "what", "when", "where", "will", "with", "you", "your", "me", "have", "has", "not", "get"}


def terms(text: str) -> list[str]:
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w
            for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]


CHUNKS = [(f"{a}#{n}", title, body) for a, title, text in ARTICLES for n, body in enumerate(text.split("\n\n"), 1)]
_DOCS = [Counter(terms(f"{title} {body}")) for _, title, body in CHUNKS]
_DF = Counter(t for d in _DOCS for t in d)
_AVG = sum(sum(d.values()) for d in _DOCS) / len(_DOCS)
THRESHOLD = 1.5


def search(query: str, k: int = 3) -> list[dict]:
    scored = []
    for (cid, title, body), d in zip(CHUNKS, _DOCS, strict=True):
        size = sum(d.values())
        s = sum(math.log(1 + (len(_DOCS) - _DF[t] + 0.5) / (_DF[t] + 0.5)) * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * size / _AVG))
                for t in set(terms(query)) if t in d)
        if s > 0:
            scored.append({"chunk": cid, "title": title, "text": body, "score": round(s, 2)})
    return sorted(scored, key=lambda x: -x["score"])[:k]
