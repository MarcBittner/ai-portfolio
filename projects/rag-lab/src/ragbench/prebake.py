"""Regenerate data/findings.json from the offline default sweep.

    python -m ragbench.prebake
"""

import json
from pathlib import Path

from ragbench.bench import DEFAULT_GRID, Config, expand_grid, run_config, sweep

OUT = Path(__file__).parent / "data" / "findings.json"


def _m(cfg: Config) -> dict:
    r = run_config(cfg)
    return {"key": r["key"], **{k: r["metrics"][k]
                                for k in ("hit_at_1", "mrr", "ndcg_at_10",
                                          "context_precision")}}


def build() -> dict:
    g = DEFAULT_GRID
    board = sweep(expand_grid(g["chunkers"], g["sizes"], g["overlaps"], g["embedders"],
                              g["retrievals"], g["rerankers"], g["k"]))
    base = Config("recursive", 32, 0, "hash", "dense", "none", 3)
    f1 = {
        "title": "BM25 beats hashed dense retrieval; hybrid lands in between",
        "rows": [_m(Config("recursive", 32, 0, "hash", r, "none", 3))
                 for r in ("dense", "hybrid", "bm25")],
    }
    f2 = {
        "title": "A cheap lexical rerank recovers most of the dense-retrieval gap",
        "rows": [_m(base), _m(Config("recursive", 32, 0, "hash", "dense", "lexical", 3))],
    }
    return {
        "top3": [{"key": r["key"], **r["metrics"]} for r in board[:3]],
        "n_configs": len(board), "findings": [f1, f2],
    }


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
