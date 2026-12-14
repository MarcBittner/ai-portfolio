from __future__ import annotations

from avmine.corpus import QUERIES, build, gold
from avmine.search import Index

MODES = ("bm25", "vector", "hybrid")
K = 20
_CACHE: dict | None = None


def run(index: Index | None = None) -> dict:
    global _CACHE
    if index is None and _CACHE:
        return _CACHE
    idx = index or Index(build())
    rows = []
    for text, attrs in QUERIES:
        g = gold(attrs, idx.clips)
        row = {"query": text, "relevant": len(g)}
        for m in MODES:
            got = {idx.clips[i].id for i, _ in idx.rank(text, m, K)}
            row[m] = round(len(got & g) / max(1, min(K, len(g))), 3)
        rows.append(row)
    mean = {m: round(sum(r[m] for r in rows) / len(rows), 3) for m in MODES}
    gates = [
        {"gate": "Hybrid beats BM25 alone by at least 0.2", "pass": mean["hybrid"] - mean["bm25"] >= 0.2,
         "detail": f"{mean['bm25']} -> {mean['hybrid']}"},
        {"gate": "Hybrid recall at 20 is at least 0.7", "pass": mean["hybrid"] >= 0.7,
         "detail": str(mean["hybrid"])},
        {"gate": "Every query has at least 3 relevant clips", "pass": all(r["relevant"] >= 3 for r in rows),
         "detail": f"min {min(r['relevant'] for r in rows)}"},
    ]
    out = {"k": K, "mean_recall": mean, "queries": rows, "gates": gates,
           "passed": all(g["pass"] for g in gates),
           "note": "In this set the concept embedder knows every paraphrase, so vector alone scores highest; "
                   "hybrid is the safety net for terms an embedder has never seen. Synthetic clips and a rule-built concept embedder: this measures the retrieval "
                   "pipeline, not how a trained multimodal model would score on real fleet data."}
    if index is None:
        _CACHE = out
    return out
