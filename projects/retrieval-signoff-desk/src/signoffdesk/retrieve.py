import json
import math
import os
import re
from collections import Counter
from functools import cache, lru_cache
from pathlib import Path

import numpy as np

CORPUS = json.loads((Path(__file__).parent / "corpus.json").read_text())
USERS = CORPUS["users"]
MODEL = "minishlab/potion-base-8M"
VECTOR_FLOOR, KEYWORD_FLOOR = 0.4, 0.35
STOP = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "has", "have", "how", "i",
    "if", "in", "is", "it", "may", "of", "on", "or", "our", "the", "their", "them", "to", "we", "what", "when",
    "which", "who", "with",
})
SUPERSEDED = {d["supersedes"] for d in CORPUS["documents"] if d["supersedes"]}


@lru_cache(maxsize=1)
def _model():
    from model2vec import StaticModel

    return StaticModel.from_pretrained(os.environ.get("EMBEDDING_MODEL_DIR") or MODEL)


def embed(texts):
    v = np.asarray(_model().encode(texts), dtype=np.float32)
    n = np.linalg.norm(v, axis=1, keepdims=True)
    return v / np.where(n == 0, 1, n)


def terms(text):
    return [t.rstrip("s") for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def chunk(body, size=60, overlap=10):
    """Paragraph first; a paragraph over `size` words is split with `overlap`. Returns (start, end) character spans."""
    spans = []
    for para in re.finditer(r"[^\n]+", body):
        words = [(m.start() + para.start(), m.end() + para.start()) for m in re.finditer(r"\S+", para.group())]
        for i in range(0, max(len(words) - overlap, 1), size - overlap):
            part = words[i : i + size]
            spans.append((part[0][0], part[-1][1]))
    return spans


@cache
def index():
    chunks = []
    for d in CORPUS["documents"]:
        for n, (a, b) in enumerate(chunk(d["body"])):
            chunks.append({"doc": d, "n": n, "start": a, "end": b, "text": d["body"][a:b]})
    texts = [f"{c['doc']['title']}. {c['text']}" for c in chunks]
    bags = [Counter(terms(t)) for t in texts]
    df = Counter(t for bag in bags for t in bag)
    return chunks, bags, df, embed(texts)


def readable(doc, groups):
    # A document without groups is readable by nobody.
    return bool(set(doc["allowed_groups"]) & set(groups))


def _bm25(query, ids, bags, df):
    total = len(bags)
    mean = sum(sum(b.values()) for b in bags) / total
    scores = {}
    for i in ids:
        length = sum(bags[i].values())
        score = 0.0
        for t in set(terms(query)):
            tf = bags[i][t]
            if tf:
                idf = math.log(1 + (total - df[t] + 0.5) / (df[t] + 0.5))
                score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / mean))
        if score:
            scores[i] = score
    return sorted(scores, key=lambda i: (-scores[i], i))


def search(query, groups, mode="hybrid", top_k=3, product=None, include_superseded=False):
    chunks, bags, df, vectors = index()
    # Filters run before ranking, so a withheld chunk never competes for a place.
    ids = [
        i
        for i, c in enumerate(chunks)
        if readable(c["doc"], groups)
        and (include_superseded or c["doc"]["id"] not in SUPERSEDED)
        and (product is None or c["doc"]["product"] in (product, "all"))
    ]
    similarity = {}
    if ids:
        similarity = {i: float(s) for i, s in zip(ids, vectors[ids] @ embed([query])[0])}
    ranks = []
    if mode == "keyword":
        ranks.append(_bm25(query, ids, bags, df))
    else:
        if mode == "hybrid":
            # A shared word alone does not ground an answer.
            ranks.append([i for i in _bm25(query, ids, bags, df) if similarity[i] >= KEYWORD_FLOOR])
        ranks.append(sorted((i for i in ids if similarity[i] >= VECTOR_FLOOR), key=lambda i: (-similarity[i], i)))
    fused = Counter()
    for order in ranks:
        for place, i in enumerate(order):
            fused[i] += 1 / (60 + place + 1)
    best = sorted(fused, key=lambda i: (-fused[i], i))[:top_k]
    return [citation(chunks[i], fused[i]) for i in best]


def citation(c, score):
    d = c["doc"]
    path = d["site"].lower().replace(" ", "-")
    return {
        "text": c["text"],
        "score": round(score, 5),
        "citation": {
            "document_id": d["id"],
            "chunk_id": f"{d['id']}#{c['n']}",
            "title": d["title"],
            "source": d["source"],
            "uri": f"{d['source']}://{path}/{d['id']}",
            "char_start": c["start"],
            "char_end": c["end"],
            "last_modified": d["modified"],
        },
    }
