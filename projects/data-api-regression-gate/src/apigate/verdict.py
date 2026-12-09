"""Gate rules. Pure functions over measured results: the model never decides."""

from __future__ import annotations

import math

# Both the median and the tail must move, so one slow sample cannot fail a release.
P99_RATIO, P50_RATIO, MIN_DELTA_MS = 2.0, 1.8, 3.0


def percentile(samples: list[float], q: float) -> float:
    ordered = sorted(samples)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def compare(base: dict, cand: dict) -> list[dict]:
    """Findings for one request. A result is {status, rows, ids, orgs, keys, p50, p99}."""
    found = []
    if cand["foreign_rows"] > base["foreign_rows"]:
        found.append({"kind": "access", "detail":
                      f"returns {cand['foreign_rows']} rows belonging to another organisation"})
    elif base["status"] >= 400 and cand["status"] < 300 and cand["rows"]:
        found.append({"kind": "access", "detail": "a refused caller can now read rows"})
    if base["status"] < 300 and cand["status"] >= 300:
        found.append({"kind": "breaking",
                      "detail": f"HTTP {base['status']} became {cand['status']}: {cand['error']}"})
    elif cand["status"] < 300 and base["status"] < 300:
        missing = sorted(set(base["keys"]) - set(cand["keys"]))
        if missing:
            found.append({"kind": "breaking", "detail": "fields gone: " + ", ".join(missing)})
        elif cand["ids"] != base["ids"] and not found:
            found.append({"kind": "breaking",
                          "detail": f"different rows ({base['rows']} before, {cand['rows']} now)"})
    if (cand["status"] < 300 and cand["p99"] >= base["p99"] * P99_RATIO
            and cand["p50"] >= base["p50"] * P50_RATIO
            and cand["p99"] - base["p99"] >= MIN_DELTA_MS):
        found.append({"kind": "latency",
                      "detail": f"p99 {base['p99']:.1f} ms became {cand['p99']:.1f} ms"})
    return found


ORDER = ("access", "breaking", "latency")


def verdict(findings: list[dict]) -> str:
    kinds = {f["kind"] for f in findings}
    return next((k for k in ORDER if k in kinds), "pass")
