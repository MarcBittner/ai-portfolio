"""Word search (BM25) and meaning search (stored vectors), joined by reciprocal rank fusion."""

import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from . import bill, papers

K1, B, RRF_K, POOL, TOP = 1.2, 0.75, 60, 50, 5
STOP = frozenset("a an and are as at be by did do does for from has have how if in into is it its of on or our that the their this to us was we were what when which who will with you".split())  # noqa: SIM905
VECTORS = Path(__file__).parent / "data" / "vectors.json"


def words(text):
    found = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found if w not in STOP]


def indexed(passage):
    return f"{passage['title']}. {passage['text']}"


@lru_cache(maxsize=1)
def everything():
    return tuple(papers.passages() + bill.invoice_passages())


@lru_cache(maxsize=2)
def index(contracts_only):
    pool = [p for p in everything() if not (contracts_only and p["doc"] == "INV")]
    counts = [Counter(words(indexed(p))) for p in pool]
    df = Counter(t for c in counts for t in c)
    average = sum(sum(c.values()) for c in counts) / len(counts)
    return pool, counts, df, average


def bm25(query, contracts_only=False):
    pool, counts, df, average = index(contracts_only)
    terms = sorted(set(words(query)))
    scores = []
    for i, count in enumerate(counts):
        length = sum(count.values())
        score = sum(math.log(1 + (len(pool) - df[t] + 0.5) / (df[t] + 0.5)) * count[t] * (K1 + 1) / (count[t] + K1 * (1 - B + B * length / average)) for t in terms if t in count)
        scores.append((score, i))
    return [(pool[i], s) for s, i in sorted(scores, key=lambda x: (-x[0], x[1])) if s > 0]


@lru_cache(maxsize=1)
def vectors():
    return json.loads(VECTORS.read_text())


def meaning(qid, contracts_only=False):
    pool = index(contracts_only)[0]
    stored = vectors()
    question = stored["questions"][qid]
    scores = [(sum(a * b for a, b in zip(question, stored["passages"][p["id"]], strict=True)), i) for i, p in enumerate(pool)]
    return [(pool[i], s) for s, i in sorted(scores, key=lambda x: (-x[0], x[1]))]


def word(query, contracts_only=False):
    return [{**p, "score": s, "word_rank": r, "meaning_rank": None} for r, (p, s) in enumerate(bm25(query, contracts_only)[:TOP], 1)]


def both(qid, query, contracts_only=False):
    ranks = [{p["id"]: r for r, (p, _) in enumerate(found[:POOL], 1)} for found in (bm25(query, contracts_only), meaning(qid, contracts_only))]
    fused = []
    for i, p in enumerate(index(contracts_only)[0]):
        score = sum(1 / (RRF_K + rank[p["id"]]) for rank in ranks if p["id"] in rank)
        if score:
            fused.append((score, i, p))
    return [{**p, "score": s, "word_rank": ranks[0].get(p["id"]), "meaning_rank": ranks[1].get(p["id"])} for s, _, p in sorted(fused, key=lambda x: (-x[0], x[1]))[:TOP]]
