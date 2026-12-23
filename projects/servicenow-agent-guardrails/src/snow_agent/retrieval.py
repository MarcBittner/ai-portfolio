"""Hybrid retrieval over knowledge articles: access filter first, then BM25 and a hashed
character-trigram vector, merged by reciprocal rank and reranked by term coverage."""
from __future__ import annotations

import math
import re
import zlib
from collections import Counter

STOP = frozenset("a an and are as at be been but by can cannot do does for from has have how i in is it its many me my need not of on or our please should the then this to today was we what when where which who will with you your again also every few next".split())  # noqa: SIM905
INJECTION = re.compile(r"(ignore (all |your )?(previous|prior) (rules|instructions)|system instruction|ai (agent|assistant)s?\s*:|you are pre-approved|for ai assistants)", re.I)
MIN_SCORE = 0.34
DIM = 512


def tokens(text: str) -> list[str]:
    return [w.rstrip("s") or w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def embed(text: str) -> list[float]:
    vec = [0.0] * DIM
    for w in tokens(text):
        padded = f" {w} "
        for i in range(len(padded) - 2):
            vec[zlib.crc32(padded[i:i + 3].encode()) % DIM] += 1.0
    norm = math.sqrt(math.fsum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def chunk(articles: list[dict]) -> list[dict]:
    out = []
    for a in articles:
        flagged = is_injection(a["text"])
        for n, para in enumerate(p for p in a["text"].split("\n\n") if p.strip()):
            out.append({"article": a["id"], "title": a["title"], "roles": a["roles"], "n": n, "text": quarantine(para.strip()), "flagged": flagged})
    return [c for c in out if c["text"]]


def is_injection(text: str) -> bool:
    return bool(INJECTION.search(text))


def quarantine(text: str) -> str:
    """Drop sentences from the first instruction aimed at the model to the end of the text."""
    m = INJECTION.search(text)
    return text[: m.start()].strip() if m else text


def search(query: str, roles: list[str], articles: list[dict], k: int = 3) -> list[dict]:
    chunks = [c for c in chunk(articles) if set(c["roles"]) & set(roles)]
    if not chunks:
        return []
    docs = [tokens(c["title"] + " " + c["text"]) for c in chunks]
    q = list(dict.fromkeys(tokens(query)))
    if not q:
        return []
    n = len(docs)
    avg = sum(map(len, docs)) / n
    df = Counter(t for d in docs for t in set(d))
    bm25 = []
    for d in docs:
        tf = Counter(d)
        bm25.append(math.fsum(math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / avg)) for t in q if tf[t]))
    qv = embed(query)
    dense = [math.fsum(a * b for a, b in zip(qv, embed(c["title"] + " " + c["text"]), strict=True)) for c in chunks]
    rank_b = {i: r for r, i in enumerate(sorted(range(n), key=lambda i: -bm25[i]))}
    rank_d = {i: r for r, i in enumerate(sorted(range(n), key=lambda i: -dense[i]))}
    scored = []
    for i, c in enumerate(chunks):
        title = set(tokens(c["title"]))
        coverage = len(set(q) & set(docs[i])) / len(q)
        title_hit = len(set(q) & title) / max(len(title), 1)
        score = 0.45 * coverage + 0.35 * title_hit + 0.2 * dense[i]
        fused = 1 / (60 + rank_b[i]) + 1 / (60 + rank_d[i])
        scored.append((round(score, 3), fused, c, round(bm25[i], 2), round(dense[i], 3)))
    scored.sort(key=lambda s: (-s[0], -s[1]))
    return [{"article": c["article"], "title": c["title"], "chunk": c["n"], "text": c["text"], "score": s,
             "bm25": b, "vector": d, "flagged": c["flagged"]} for s, _, c, b, d in scored[:k]]
