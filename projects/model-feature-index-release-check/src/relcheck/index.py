"""An inverted-file vector index over made-up account notes, measured against exact search."""

import random
from functools import lru_cache

DIM, TOPICS, DOCS, NEW_DOCS, LISTS = 12, 40, 1600, 160, 32


def _dist(a, b) -> float:
    return sum((x - y) * (x - y) for x, y in zip(a, b, strict=True))


@lru_cache(maxsize=1)
def corpus() -> tuple:
    rng = random.Random(11)
    topics = [[rng.gauss(0, 1) for _ in range(DIM)] for _ in range(TOPICS)]

    def near(t):
        return tuple(v + rng.gauss(0, 0.55) for v in topics[t])

    old = [near(rng.randrange(TOPICS)) for _ in range(DOCS - NEW_DOCS)]
    new = [near(rng.randrange(TOPICS)) for _ in range(NEW_DOCS)]
    queries = [near(rng.randrange(TOPICS)) for _ in range(40)]
    # Half of the questions are about documents written this month.
    queries += [tuple(v + rng.gauss(0, 0.2) for v in new[rng.randrange(NEW_DOCS)]) for _ in range(40)]
    return tuple(old + new), tuple(queries)


@lru_cache(maxsize=2)
def build(rebuilt: bool) -> tuple:
    docs, _ = corpus()
    ids = range(len(docs) if rebuilt else DOCS - NEW_DOCS)
    rng = random.Random(3)
    centres = [docs[i] for i in rng.sample(range(DOCS - NEW_DOCS), LISTS)]
    for _ in range(4):
        lists = [[] for _ in range(LISTS)]
        for i in ids:
            lists[min(range(LISTS), key=lambda c: _dist(docs[i], centres[c]))].append(i)
        centres = [
            tuple(sum(col) / len(m) for col in zip(*(docs[i] for i in m), strict=True)) if m else centres[c]
            for c, m in enumerate(lists)
        ]
    return tuple(centres), tuple(tuple(m) for m in lists)


@lru_cache(maxsize=1)
def exact() -> tuple:
    docs, queries = corpus()
    return tuple(frozenset(sorted(range(len(docs)), key=lambda i: _dist(q, docs[i]))[:5]) for q in queries)


@lru_cache(maxsize=64)
def measure(rebuilt: bool, probes: int) -> dict:
    docs, queries = corpus()
    centres, lists = build(rebuilt)
    hits, scanned = 0, 0
    for q, truth in zip(queries, exact(), strict=True):
        near = sorted(range(LISTS), key=lambda c: _dist(q, centres[c]))[:probes]
        cand = [i for c in near for i in lists[c]]
        scanned += len(cand) + LISTS
        hits += len(truth & set(sorted(cand, key=lambda i: _dist(q, docs[i]))[:5]))
    return {
        "recall": hits / (5 * len(queries)),
        "scanned": scanned // len(queries),
        "missing_docs": len(docs) - sum(len(m) for m in lists),
    }
