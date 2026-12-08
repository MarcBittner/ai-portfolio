"""Causal graph inference: PC skeleton search with Fisher-z tests, bootstrap edge stability, linear SEM for effects."""
import math
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations

import numpy as np

from cmrp.data import COLS, TIER

ALPHA = 0.001
KEEP = 0.6
BOOT = 8


def _pcorr(c: np.ndarray, i: int, j: int, s: tuple[int, ...]) -> float:
    idx = [i, j, *s]
    p = np.linalg.pinv(c[np.ix_(idx, idx)])
    return float(-p[0, 1] / math.sqrt(max(p[0, 0] * p[1, 1], 1e-12)))


def _indep(c: np.ndarray, n: int, i: int, j: int, s: tuple[int, ...]) -> bool:
    r = max(min(_pcorr(c, i, j, s), 0.9999), -0.9999)
    z = 0.5 * math.log((1 + r) / (1 - r)) * math.sqrt(max(n - len(s) - 3, 1))
    return math.erfc(abs(z) / math.sqrt(2)) > ALPHA


def pc(x: np.ndarray) -> tuple[set[frozenset], set[tuple[int, int]]]:
    """Return (undirected skeleton edges, directed edges (a, b) meaning a -> b) after v-structure and Meek orientation."""
    n, p = x.shape
    c = np.corrcoef(x, rowvar=False)
    adj = {i: set(range(p)) - {i} for i in range(p)}
    sep: dict[frozenset, tuple[int, ...]] = {}
    level = 0
    while any(len(a) - 1 >= level for a in adj.values()):
        for i, j in [(a, b) for a in range(p) for b in range(a + 1, p) if b in adj[a]]:
            for s in combinations(sorted(adj[i] - {j}), level):
                if _indep(c, n, i, j, s):
                    adj[i].discard(j)
                    adj[j].discard(i)
                    sep[frozenset((i, j))] = s
                    break
        level += 1
    skel = {frozenset((i, j)) for i in adj for j in adj[i]}
    d: set[tuple[int, int]] = set()
    for k in range(p):
        for i, j in combinations(sorted(adj[k]), 2):
            if j not in adj[i] and k not in sep.get(frozenset((i, j)), ()):
                d.add((i, k))
                d.add((j, k))
    d = {(a, b) for a, b in d if (b, a) not in d}
    changed = True
    while changed:
        changed = False
        for e in skel:
            a, b = tuple(e)
            if (a, b) in d or (b, a) in d:
                continue
            for u, v in ((a, b), (b, a)):
                if any((w, u) in d and v not in adj[w] and w != v for w in adj[u]):
                    d.add((u, v))
                    changed = True
                    break
    return skel, d


def _task(args: tuple[np.ndarray, int]) -> tuple[set[frozenset], set[tuple[int, int]]]:
    x, seed = args
    rng = np.random.default_rng(seed)
    return pc(x[rng.integers(0, len(x), len(x))])


def discover(data: dict[str, np.ndarray], workers: int = 4) -> dict:
    """Stability-selected graph. Bootstrap resamples run as independent tasks on a pool; the task
    function is what a Ray remote would wrap. Undirected leftovers follow the known tier order."""
    x = np.column_stack([data[c] for c in COLS])
    skel, d = pc(x)
    with ThreadPoolExecutor(workers) as ex:
        runs = list(ex.map(_task, [(x, s) for s in range(BOOT)]))
    edges = []
    for e in sorted(skel, key=lambda e: sorted(e)):
        a, b = sorted(e)
        conf = sum(e in r[0] for r in runs) / BOOT
        if conf < KEEP:
            continue
        if (a, b) in d:
            src, dst = a, b
        elif (b, a) in d:
            src, dst = b, a
        else:
            src, dst = (a, b) if TIER[COLS[a]] <= TIER[COLS[b]] else (b, a)
        edges.append({"from": COLS[src], "to": COLS[dst], "confidence": conf, "oriented_by": "data" if (src, dst) in d else "tier order"})
    return {"edges": edges, "stability": float(np.mean([e["confidence"] for e in edges])) if edges else 0.0,
            "min_confidence": min((e["confidence"] for e in edges), default=0.0)}


def edge_set(g: dict) -> set[tuple[str, str]]:
    return {(e["from"], e["to"]) for e in g["edges"]}


def shd(truth: set[tuple[str, str]], est: set[tuple[str, str]]) -> int:
    """Structural Hamming distance: one per missing, extra or reversed edge."""
    def pairs(s: set[tuple[str, str]]) -> dict[frozenset, tuple[str, str]]:
        return {frozenset(e): e for e in s}

    t, e = pairs(truth), pairs(est)
    return sum(1 for p in t.keys() | e.keys() if t.get(p) != e.get(p))


def fit_sem(edges: set[tuple[str, str]], data: dict[str, np.ndarray]) -> dict[str, dict[str, float]]:
    coefs: dict[str, dict[str, float]] = {}
    for c in COLS:
        ps = sorted(p for p, ch in edges if ch == c)
        if not ps:
            continue
        a = np.column_stack([data[p] for p in ps] + [np.ones(len(data[c]))])
        w = np.linalg.lstsq(a, data[c], rcond=None)[0]
        coefs[c] = dict(zip(ps, (float(v) for v in w[:-1]), strict=True))
    return coefs


def effect(coefs: dict[str, dict[str, float]], treat: str, outcome: str) -> float:
    """Total effect of one unit of `treat` on `outcome` through the fitted graph."""
    idx = {c: i for i, c in enumerate(COLS)}
    b = np.zeros((5, 5))
    for c, ps in coefs.items():
        for p, w in ps.items():
            b[idx[c], idx[p]] = w
    return float(np.linalg.inv(np.eye(5) - b)[idx[outcome], idx[treat]])
