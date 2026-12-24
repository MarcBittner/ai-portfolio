import math
import re
from collections import Counter

from .data import PASSAGES

STOPWORDS = set("a an and are am be by can do does for from how i if in is it me my of on or so that the this to was what when why will with you your".split())  # noqa: SIM905


def tokens(text: str) -> list[str]:
    return [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


_DOCS = [(pid, title, body, Counter(tokens(f"{title} {title} {body}"))) for pid, title, body in PASSAGES]
_AVG = sum(sum(d[3].values()) for d in _DOCS) / len(_DOCS)


def search(query: str, k: int = 2) -> list[dict]:
    """BM25 over the help passages; no match returns an empty list."""
    scored = []
    for pid, title, body, tf in _DOCS:
        length, score = sum(tf.values()), 0.0
        for term in set(tokens(query)):
            if term not in tf:
                continue
            df = sum(term in d[3] for d in _DOCS)
            idf = math.log(1 + (len(_DOCS) - df + 0.5) / (df + 0.5))
            score += idf * tf[term] * 2.2 / (tf[term] + 1.2 * (0.25 + 0.75 * length / _AVG))
        if score > 0.9:
            scored.append({"id": pid, "title": title, "text": body, "score": round(score, 2)})
    return sorted(scored, key=lambda p: -p["score"])[:k]
