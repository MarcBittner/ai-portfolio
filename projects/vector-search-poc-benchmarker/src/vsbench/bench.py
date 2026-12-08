"""Benchmark every index design on a prospect corpus against an exact baseline."""

from __future__ import annotations

import math
import statistics
import time
from dataclasses import dataclass

import numpy as np

from vsbench.chunking import Chunk, canonical, chunk_prospect
from vsbench.corpus import Prospect
from vsbench.embed import Embedder
from vsbench.index import IVF, SQ8, Flat

CHUNK_SIZES = (40, 80, 160)
INDEXES = ("flat", "sq8", "ivf25", "ivf50")
FILTER_MODES = ("pre", "post")
K = 10
HIT_K = 5

PRICE = {
    "prod_dim": 1024,
    "scan_usd_per_gb": 0.00002,
    "storage_usd_per_gb_month": 0.25,
}
BASELINE = "c80-flat-pre"


@dataclass(frozen=True)
class Design:
    chunk: int
    index: str
    filter: str

    @property
    def id(self) -> str:
        return f"c{self.chunk}-{self.index}-{self.filter}"


def all_designs() -> list[Design]:
    return [Design(c, i, f) for c in CHUNK_SIZES for i in INDEXES for f in FILTER_MODES]


class Built:
    def __init__(self, p: Prospect, chunk_words: int):
        self.chunks: list[Chunk] = chunk_prospect(p, chunk_words)
        self.emb = Embedder([c.text for c in self.chunks])
        self.vecs = self.emb.many([c.text for c in self.chunks])
        self.meta = np.array([c.meta for c in self.chunks])
        self.qvecs = np.stack([self.emb.one(q.text) for q in p.queries])
        self.exact = Flat(self.vecs, self.meta)
        self.indexes = {
            "flat": self.exact,
            "sq8": SQ8(self.vecs, self.meta),
            "ivf25": IVF(self.vecs, self.meta, 0.25),
            "ivf50": IVF(self.vecs, self.meta, 0.5),
        }


def _doc_ranking(chunks: list[Chunk], ids: list[int]) -> list[str]:
    seen: list[str] = []
    for i in ids:
        d = canonical(chunks[i].doc)
        if d not in seen:
            seen.append(d)
    return seen


def run_design(p: Prospect, built: Built, d: Design) -> dict:
    idx = built.indexes[d.index]
    recalls, hits, times, scanned = [], [], [], []
    for qi, q in enumerate(p.queries):
        qv = built.qvecs[qi]
        truth, _ = built.exact.search(qv, K, q.filter_value, "pre")
        runs = []
        for _ in range(3):
            t0 = time.perf_counter()
            got, scan = idx.search(qv, K, q.filter_value, d.filter)
            runs.append((time.perf_counter() - t0) * 1000)
        times.append(statistics.median(runs))
        scanned.append(scan)
        recalls.append(len(set(got) & set(truth)) / max(1, len(truth)) if truth else 1.0)
        hits.append(float(q.gold in _doc_ranking(built.chunks, got)[:HIT_K]))
    n = len(built.chunks)
    frac = float(np.mean(scanned)) / n
    bpd = idx.bytes_per_dim
    prod_vectors = p.prod_docs * n / len({canonical(c.doc) for c in built.chunks})
    gb_total = prod_vectors * PRICE["prod_dim"] * bpd / 1e9
    per_query = frac * gb_total * PRICE["scan_usd_per_gb"]
    storage = gb_total * PRICE["storage_usd_per_gb_month"]
    return {
        "id": d.id, "chunk_words": d.chunk, "index": d.index, "filter": d.filter,
        "vectors": n,
        "ann_recall": round(float(np.mean(recalls)), 3),
        "hit5": round(float(np.mean(hits)), 3),
        "p50_ms": round(statistics.median(times), 3),
        "p95_ms": round(float(np.percentile(times, 95)), 3),
        "scanned_pct": round(frac * 100, 1),
        "cost_per_1k_queries": round(per_query * 1000, 3),
        "storage_usd_month": round(storage, 2),
        "monthly_usd": round(per_query * p.monthly_queries + storage, 2),
        "prod_vectors_m": round(prod_vectors / 1e6, 2),
    }


_CACHE: dict[tuple, dict] = {}


def fingerprint(p: Prospect) -> tuple:
    return (p.id, p.defect, p.precomputed_dim, len(p.docs), hash(tuple(d.meta for d in p.docs)))


def benchmark(p: Prospect, designs: list[Design] | None = None) -> dict:
    key = (fingerprint(p), tuple(x.id for x in designs) if designs else None)
    if key in _CACHE:
        return _CACHE[key]
    rows = []
    built_by_size: dict[int, Built] = {}
    for d in designs or all_designs():
        built = built_by_size.setdefault(d.chunk, Built(p, d.chunk))
        rows.append(run_design(p, built, d))
    base = next((r for r in rows if r["id"] == BASELINE), None)
    for r in rows:
        r["speedup_vs_baseline"] = (
            round(base["p50_ms"] / r["p50_ms"], 2) if base and r["p50_ms"] else None)
    out = {"queries": len(p.queries), "k": K, "hit_k": HIT_K, "baseline": BASELINE,
           "price_card": {**PRICE, "note": "illustrative, not a vendor price list"},
           "monthly_queries": p.monthly_queries, "prod_docs": p.prod_docs, "designs": rows}
    _CACHE[key] = out
    return out


def fmt_usd(x: float) -> str:
    return f"${x:,.0f}" if x >= 100 else f"${x:,.2f}"


def finite(x: float) -> bool:
    return not (math.isnan(x) or math.isinf(x))
