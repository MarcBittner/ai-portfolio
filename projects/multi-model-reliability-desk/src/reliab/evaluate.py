"""Offline eval with stored answer keys: the exact finding codes each scenario must raise, plus a control with none. The model is not in this loop."""

from __future__ import annotations

from collections import Counter

from . import engine
from .scenarios import SCENARIOS

KEYS = {
    "provider-outage": sorted(["BURN_PAGE", "CHAIN_DEADLINE", "SHARED_FAMILY", "ORG_NO_LIMIT", "ORG_OVER_LIMIT", "ORG_NOISY"]),
    "single-provider": sorted(["CHAIN_AVAILABILITY", "BUDGET_LOW"]),
    "healthy-service": [],
}
FLOORS = {"precision": 1.0, "recall": 1.0, "fix_verified": 1.0}


def run() -> dict:
    tp = fp = fn = fixes = verified = left = 0
    per: dict[str, dict] = {}
    scen = {}
    for sid, key in KEYS.items():
        rev = engine.review(SCENARIOS[sid].text)
        found = sorted(f["code"] for f in rev["findings"])
        a, b = Counter(found), Counter(key)
        for code in set(a) | set(b):
            m = per.setdefault(code, {"tp": 0, "fp": 0, "fn": 0})
            m["tp"] += min(a[code], b[code])
            m["fp"] += max(a[code] - b[code], 0)
            m["fn"] += max(b[code] - a[code], 0)
        tp += sum((a & b).values())
        fp += sum((a - b).values())
        fn += sum((b - a).values())
        cfg = [f for f in rev["findings"] if f["kind"] == "config"]
        fixes += len(cfg)
        verified += sum(1 for f in cfg if f["verified"])
        left += len(rev["after"]["config_left"])
        scen[sid] = {"expected": key, "found": found, "match": found == key, "config_left_after_fixes": len(rev["after"]["config_left"])}
    for m in per.values():
        m["precision"] = round(m["tp"] / (m["tp"] + m["fp"]), 3) if m["tp"] + m["fp"] else 1.0
        m["recall"] = round(m["tp"] / (m["tp"] + m["fn"]), 3) if m["tp"] + m["fn"] else 1.0
    metrics = {"precision": round(tp / (tp + fp), 3) if tp + fp else 1.0, "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0, "fix_verified": round(verified / fixes, 3) if fixes else 1.0}
    return {"scenarios": scen, "per_code": dict(sorted(per.items())), "metrics": metrics, "floors": FLOORS, "config_left_after_fixes": left,
            "passed": all(metrics[k] >= v for k, v in FLOORS.items()) and left == 0}
