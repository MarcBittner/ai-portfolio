"""BM25, TF-IDF cosine over words and character trigrams, rank fusion, and graph expansion."""
import math
import re
from collections import Counter

from iei import data, graphstore

MODES = ("keyword", "vector", "hybrid", "hybrid+graph")
BY_ID = {d["id"]: d for d in data.DOCS}
STOP = frozenset({"a", "an", "and", "at", "be", "before", "by", "for", "from", "had", "i", "in", "is", "it", "no", "not", "of",
                  "on", "or", "the", "to", "was", "were", "while", "with"})


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def grams(text: str) -> list[str]:
    ws = words(text)
    return ws + [f"#{w[i:i + 3]}" for w in ws for i in range(len(w) - 2)]


def _text(d: dict) -> str:
    return f"{d['title']} {d['text']}"


def scoped(incident: str) -> list[dict]:
    return [d for d in data.DOCS if d["case"] in ("", incident)]


def bm25(query: str, docs: list[dict]) -> list[str]:
    toks = {d["id"]: words(_text(d)) for d in docs}
    avg = sum(map(len, toks.values())) / len(toks)
    df = Counter(w for t in toks.values() for w in set(t))
    scores = {}
    for i, t in toks.items():
        tf = Counter(t)
        scores[i] = sum(
            math.log(1 + (len(docs) - df[w] + 0.5) / (df[w] + 0.5)) * tf[w] * 2.5 / (tf[w] + 1.5 * (0.25 + 0.75 * len(t) / avg))
            for w in set(words(query)) if tf[w])
    return [i for i, s in sorted(scores.items(), key=lambda x: (-x[1], x[0])) if s > 0]


def vector(query: str, docs: list[dict]) -> list[str]:
    toks = {d["id"]: Counter(grams(_text(d))) for d in docs}
    df = Counter(g for t in toks.values() for g in t)

    def vec(c: Counter) -> dict:
        v = {g: n * math.log((1 + len(docs)) / (1 + df[g])) for g, n in c.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {g: x / norm for g, x in v.items()}

    q = vec(Counter(grams(query)))
    scores = {i: sum(x * q.get(g, 0) for g, x in vec(t).items()) for i, t in toks.items()}
    return [i for i, s in sorted(scores.items(), key=lambda x: (-x[1], x[0])) if s > 0]


def fuse(*rankings: list[str]) -> list[str]:
    score: Counter = Counter()
    for r in rankings:
        for n, i in enumerate(r):
            score[i] += 1 / (60 + n)
    return [i for i, _ in sorted(score.items(), key=lambda x: (-x[1], x[0]))]


def search(incident: str, query: str, mode: str, k: int = 8) -> list[dict]:
    """Returns [{id, via}] in rank order; graph mode adds documents linked to required controls."""
    docs = scoped(incident)
    if mode == "keyword":
        ranked = bm25(query, docs)
    elif mode == "vector":
        ranked = vector(query, docs)
    else:
        ranked = fuse(bm25(query, docs), vector(query, docs))
    hits = [{"id": i, "via": mode.split("+")[0]} for i in ranked[:k]]
    if mode == "hybrid+graph":
        req = graphstore.required_controls(incident)
        seen = {h["id"] for h in hits}
        extra = [p for _, p in req] + graphstore.linked_docs(incident, [c for c, _ in req])
        for i in extra:
            if i not in seen:
                seen.add(i)
                hits.append({"id": i, "via": "graph"})
    return hits
