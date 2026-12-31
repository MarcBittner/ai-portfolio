"""Three retrievers and the offline score. The vector side is co-occurrence vectors built from the articles, not a learned embedding model."""

import math
import random
import re
from collections import Counter
from functools import lru_cache

from .corpus import UNANSWERABLE, documents, questions

SYSTEMS = ("keyword", "vector", "hybrid")
_COMMON = (
    "a an and are at be can do does for from get how i in is it its me my not of on or the to up what when where "
    "who will with you your"
)
STOP = frozenset(_COMMON.split())
# Under this similarity nothing is answered. Set by hand on these same questions, so the decline figures are optimistic.
FLOOR = 0.7


def words(text):
    out = []
    for w in re.findall(r"[a-z]+-\d+|[a-z]+", text.lower()):
        if w not in STOP:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def _unit(vec):
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {k: v / norm for k, v in vec.items()}


@lru_cache(maxsize=1)
def index():
    """Search looks only at the articles; word vectors are learned from each article together with its chat note."""
    docs, notes = [d for d in documents() if d["kind"] == "article"], [d for d in documents() if d["kind"] == "chat note"]
    bags = [Counter(words(d["text"])) for d in docs]
    contexts = [bag + Counter(words(note["text"])) for bag, note in zip(bags, notes, strict=True)]
    n = len(docs)
    df = Counter(w for bag in contexts for w in bag)
    idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
    together = {w: Counter() for w in df}
    for context in contexts:
        for w in context:
            for other in context:
                together[w][other] += 1
    wordvec = {w: _unit({o: c * idf[o] / df[w] for o, c in ctx.items()}) for w, ctx in together.items()}
    docvec = []
    for bag in bags:
        total = Counter()
        for w in bag:
            for k, v in wordvec[w].items():
                total[k] += idf[w] * v
        docvec.append(_unit(total))
    return docs, bags, idf, wordvec, docvec


def keyword_scores(query):
    docs, bags, idf, _, _ = index()
    mean = sum(sum(b.values()) for b in bags) / len(bags)
    scores = []
    for bag in bags:
        length = sum(bag.values())
        scores.append(sum(idf[w] * bag[w] * 2.2 / (bag[w] + 1.2 * (0.25 + 0.75 * length / mean)) for w in set(words(query)) if w in bag))
    return scores


def vector_scores(query):
    _, _, idf, wordvec, docvec = index()
    total = Counter()
    for w in words(query):
        for k, v in wordvec.get(w, {}).items():
            total[k] += idf[w] * v
    q = _unit(total)
    return [sum(v * d.get(k, 0.0) for k, v in q.items()) for d in docvec]


def rank(query, system):
    """Document ids, best first. Documents with no score are left out."""
    def order(scores):
        return [i for i in sorted(range(len(scores)), key=lambda i: (-scores[i], i)) if scores[i] > 0]

    if system == "keyword":
        return order(keyword_scores(query))
    if system == "vector":
        return order(vector_scores(query))
    fused = Counter()
    for ranked in (order(keyword_scores(query)), order(vector_scores(query))):
        for place, doc in enumerate(ranked[:20]):
            fused[doc] += 1 / (10 + place)
    return sorted(fused, key=lambda d: (-fused[d], d))


def ndcg(ranked, relevant):
    """One relevant document per question."""
    for place, doc in enumerate(ranked[:10]):
        if doc == relevant:
            return round(1 / math.log2(place + 2), 3)
    return 0.0


def answer_from(query, ranked):
    if not ranked or vector_scores(query)[ranked[0]] < FLOOR:
        return None
    doc = index()[0][ranked[0]]
    return {"text": doc["text"], "cites": doc["title"]}


def search(query, system):
    docs = index()[0]
    ranked = rank(query, system)
    return {"query": query, "system": system, "answer": answer_from(query, ranked), "results": [docs[i] for i in ranked[:3]]}


def _interval(diffs, seed=7):
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(2000))
    return [round(means[50], 3), round(means[1949], 3)]


@lru_cache(maxsize=1)
def evaluate():
    docs = index()[0]
    article = {d["topic"]: i for i, d in enumerate(docs)}
    asked = questions()
    systems, per = {}, {}
    for system in SYSTEMS:
        rows = []
        for item in asked:
            ranked = rank(item["q"], system)
            want = article[item["topic"]]
            rows.append({
                "type": item["type"], "q": item["q"], "recall1": float(ranked[:1] == [want]), "recall3": float(want in ranked[:3]),
                "ndcg": ndcg(ranked, want), "got": docs[ranked[0]]["title"] if ranked else "nothing", "want": docs[want]["title"],
            })
        per[system] = rows

        def mean(key, subset):
            return round(sum(r[key] for r in subset) / len(subset), 3)

        declined = sum(answer_from(q, rank(q, system)) is None for q in UNANSWERABLE)
        given = [(answer_from(item["q"], rank(item["q"], system)), article[item["topic"]]) for item in asked]
        systems[system] = {k: mean(k, rows) for k in ("recall1", "recall3", "ndcg")}
        systems[system] |= {
            "by_type": {t: mean("recall1", [r for r in rows if r["type"] == t]) for t in ("code", "everyday words")},
            "declined": declined,
            "right": sum(a is not None and a["cites"] == docs[want]["title"] for a, want in given),
            "wrong": sum(a is not None and a["cites"] != docs[want]["title"] for a, want in given),
        }
    base = per["keyword"]
    compare = {}
    for system in ("vector", "hybrid"):
        diffs = [a["ndcg"] - b["ndcg"] for a, b in zip(per[system], base, strict=True)]
        compare[system] = {"gain": round(sum(diffs) / len(diffs), 3), "interval": _interval(diffs)}
    misses = {s: [{k: r[k] for k in ("q", "type", "got", "want")} for r in per[s] if not r["recall1"]] for s in SYSTEMS}
    return {
        "documents": len(docs), "questions": len(asked), "unanswerable": len(UNANSWERABLE),
        "systems": systems, "against_keyword": compare, "misses": misses,
    }
