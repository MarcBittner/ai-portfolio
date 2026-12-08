"""One review = detect, rank risks, rerun hardened, compare against the clean reference."""
from __future__ import annotations

from functools import lru_cache

from . import checks, data, pipeline, risk


@lru_cache(maxsize=64)
def _review(defects: frozenset[str], seed: int) -> dict:
    rows = data.generate(defects, seed)
    ref = pipeline.run_hardened(data.clean_reference(seed))
    findings = checks.detect(rows)
    reg = risk.register(findings, data.CREATORS)
    frag, hard = pipeline.run_fragile(rows), pipeline.run_hardened(rows)
    top = sorted(hard["scores"].items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    return {
        "dataset": {"creators": data.CREATORS, "days": data.DAYS, "rows": len(rows), "defects": sorted(defects), "seed": seed},
        "crashes": checks.crash_clusters(rows),
        "register": reg,
        "fragile": {"ok": frag["ok"], "error": frag["error"], "scored": len(frag["scores"]),
                    "rank_corr_vs_clean": pipeline.spearman(frag["scores"], ref["scores"]),
                    "properties": checks.properties(pipeline.run_fragile, rows)},
        "hardened": {"ok": True, "scored": len(hard["scores"]), "skipped": hard["skipped"], "fixed": hard["fixed"],
                     "rank_corr_vs_clean": pipeline.spearman(hard["scores"], ref["scores"]),
                     "properties": checks.properties(pipeline.run_hardened, rows),
                     "top5": [{"creator": c, "score": s} for c, s in top]},
    }


def review(defects: set[str] | frozenset[str], seed: int = 7) -> dict:
    return _review(frozenset(defects), seed)
