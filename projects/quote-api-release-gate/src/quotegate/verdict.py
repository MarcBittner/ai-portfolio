"""Gate rules. Pure functions over measured results: the model never decides."""

from __future__ import annotations

import math

# On a small shared host p99 jumps with scheduling noise while p50 holds, so a doubled median
# is enough on its own, and a doubled tail counts only when the median moved with it.
P50_ALONE, P99_RATIO, P50_WITH_P99, MIN_DELTA_MS = 2.0, 2.0, 1.5, 2.0


def percentile(samples: list[float], q: float) -> float:
    ordered = sorted(samples)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def data_diff(base: dict, cand: dict) -> str:
    """Same rows, same fields: say which values moved. Empty when none did."""
    changed = []
    for key, old in base.items():
        new = cand.get(key, old)
        fields = [f for f in old if f in new and old[f] != new[f]]
        if fields:
            changed.append((key, fields[0], old[fields[0]], new[fields[0]]))
    if not changed:
        return ""
    key, field, old_value, new_value = changed[0]
    return (f"values differ on {len(changed)} of {len(base)} rows, e.g. id {key}: "
            f"{field} {old_value} → {new_value}")


def compare(base: dict, cand: dict) -> list[dict]:
    """Findings for one request. A result is {status, rows, ids, keys, by_id, p50, p99}."""
    found = []
    if cand["foreign_rows"] > base["foreign_rows"]:
        found.append({"kind": "access", "detail":
                      f"returns {cand['foreign_rows']} rows belonging to another agency"})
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
        elif not found and (changed := data_diff(base["by_id"], cand["by_id"])):
            found.append({"kind": "data", "detail": changed})
    median = (cand["p50"] >= base["p50"] * P50_ALONE
              and cand["p50"] - base["p50"] >= MIN_DELTA_MS)
    tail = (cand["p99"] >= base["p99"] * P99_RATIO and cand["p50"] >= base["p50"] * P50_WITH_P99
            and cand["p99"] - base["p99"] >= MIN_DELTA_MS)
    if cand["status"] < 300 and (median or tail):
        found.append({"kind": "latency", "detail":
                      f"p50 {base['p50']:.1f} → {cand['p50']:.1f} ms, "
                      f"p99 {base['p99']:.1f} → {cand['p99']:.1f} ms"})
    return found


ORDER = ("access", "breaking", "data", "latency")


def verdict(findings: list[dict]) -> str:
    kinds = {f["kind"] for f in findings}
    return next((k for k in ORDER if k in kinds), "pass")
