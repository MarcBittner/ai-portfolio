"""Search by meaning, for free text only. Vectors were made once at build time with all-MiniLM-L6-v2."""
import hashlib
import json

from .plant import DATA

MODEL = "all-MiniLM-L6-v2"
QUESTION = "Scrap on Line 4 went up last night. Why, and what do we change?"
_vectors: dict = {}


def key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def nearest(rows: list[dict], k: int) -> list[dict]:
    if not _vectors:
        _vectors.update(json.loads((DATA / "vectors.json").read_text()))
    query = _vectors[key(QUESTION)]

    def score(row):
        return sum(a * b for a, b in zip(query, _vectors[key(row["text"])]))

    best = sorted(rows, key=score, reverse=True)[:k]
    return sorted(best, key=lambda r: r["line_no"])
