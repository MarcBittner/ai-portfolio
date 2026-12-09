"""Champion and canary routing with automatic rollback on live outcomes."""

from __future__ import annotations

import hashlib
import math
import time

from . import model

ROLLBACK_BRIER = 0.02


def bucket(path: int) -> int:
    return int(hashlib.sha256(str(path).encode()).hexdigest()[:8], 16) % 100


def canary_run(champion: dict, candidate: dict, rows: list[dict], percent: int) -> dict:
    """Route a slice to the candidate, compare once outcomes arrive. Both models also
    score the slice (shadow), so the comparison is on identical paths."""
    slice_ = [r for r in rows if bucket(r["path"]) < percent]
    t0 = time.perf_counter()
    for r in rows:
        m = candidate if bucket(r["path"]) < percent else champion
        model.predict(m["weights"], m["features"], r["values"])
    micro = (time.perf_counter() - t0) / len(rows) * 1e6
    a = model.score_metrics(champion["weights"], champion["features"], slice_)
    b = model.score_metrics(candidate["weights"], candidate["features"], slice_)
    worse = b["brier"] - a["brier"]
    rolled_back = worse > ROLLBACK_BRIER
    return {
        "percent": percent, "requests": len(rows), "canary_requests": len(slice_),
        "champion": {"version": champion["version"], **a},
        "candidate": {"version": candidate["version"], **b},
        "decision": "rolled back" if rolled_back else "promotable",
        "why": (f"candidate Brier is {worse:+.3f} against the champion on the same paths "
                f"(rollback above +{ROLLBACK_BRIER})"),
        "microseconds_per_score": round(micro, 1),
    }


def rank(m: dict, rows: list[dict], top: int = 5) -> list[dict]:
    scored = [(model.predict(m["weights"], m["features"], r["values"]), r) for r in rows]
    scored.sort(key=lambda s: -s[0])
    out = []
    for p, r in scored[:top]:
        parts = {}
        for n, w in zip(m["features"], m["weights"][1:], strict=True):
            parts[n] = w * (model._x(r["values"], [n])[1])
        drivers = sorted(parts, key=lambda n: -parts[n])[:2]
        out.append({"path": f"AP-{r['path']:05d}", "score": round(math.floor(p * 1000) / 1000, 3),
                    "drivers": drivers, "values": r["values"]})
    return out
