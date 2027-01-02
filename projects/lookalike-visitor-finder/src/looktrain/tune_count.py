"""Five settings of the simple count, as many tries as the model gets, scored on the visitors for choosing.

The candidates here are training visitors, so the visitors to be found stay untouched.
"""

import json
from pathlib import Path

import numpy as np

from lookfinder import count, score, world

RESULTS = Path(__file__).resolve().parents[1] / "lookfinder" / "results"
KNOWN = (3, 10, None)
POOL = 4000
TRIES = (
    {"halflife": 14, "log": True, "word_weight": 1.0},
    {"halflife": 7, "log": True, "word_weight": 1.0},
    {"halflife": 28, "log": True, "word_weight": 0.5},
    {"halflife": None, "log": True, "word_weight": 1.0},
    {"halflife": 7, "log": False, "word_weight": 0.5},
)


def main():
    sets = world.build()
    idf = count.fit_idf(sets["train"])
    pool = sets["train"][:POOL]
    did_pool = np.array([v["did"] for v in pool])
    queries = [v for v in sets["choose"] if v["did"]]
    did = np.array([v["did"] for v in queries])
    tried = []
    for settings in TRIES:
        candidates = count.matrix(pool, idf, settings)
        per = {}
        for n in KNOWN:
            idx, _ = score.nearest(count.matrix(queries, idf, settings, n), candidates)
            per[str(n or "all")] = round(float(score.hits(did, did_pool, idx).mean()), 3)
        tried.append({"settings": settings, "score": per, "mean": round(sum(per.values()) / len(per), 3)})
        print(tried[-1])
    best = max(tried, key=lambda t: t["mean"])
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "count.json").write_text(json.dumps({"chosen": best["settings"], "tried": tried}, indent=1) + "\n")


if __name__ == "__main__":
    main()
