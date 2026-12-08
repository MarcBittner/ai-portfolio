from __future__ import annotations

import time
from collections import defaultdict

from .candidates import CANDIDATES
from .checks import run_checks, scores
from .data import SLICES


def review(text: str, slice_: str, candidate: str) -> dict:
    cfg = CANDIDATES[candidate]
    t0 = time.perf_counter()
    findings = run_checks(text, slice_, cfg)
    return {
        "verdict": "revise" if findings else "accept",
        "findings": [f.to_dict() for f in findings],
        "scores": scores(findings),
        "ms": round((time.perf_counter() - t0) * 1000, 3),
    }


def cohen_kappa(pairs: list[tuple[str, str]]) -> float:
    n = len(pairs)
    if not n:
        return 0.0
    labels = sorted({a for p in pairs for a in p})
    po = sum(a == b for a, b in pairs) / n
    pe = sum((sum(a == k for a, _ in pairs) / n) * (sum(b == k for _, b in pairs) / n)
             for k in labels)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def _metrics(rows: list[dict]) -> dict:
    tp = sum(len(set(r["found"]) & set(r["defects"])) for r in rows)
    fn = sum(len(set(r["defects"]) - set(r["found"])) for r in rows)
    fp = sum(len(set(r["found"]) - set(r["defects"])) for r in rows)
    cm = {"tp": 0, "fn": 0, "fp": 0, "tn": 0}
    for r in rows:
        human, rev = r["verdict"] == "revise", r["pred"] == "revise"
        cm["tp" if human and rev else "fn" if human else "fp" if rev else "tn"] += 1
    n = len(rows)
    return {
        "n": n,
        "verdict_accuracy": round((cm["tp"] + cm["tn"]) / n, 4),
        "defect_recall": round(tp / (tp + fn), 4) if tp + fn else 1.0,
        "defect_precision": round(tp / (tp + fp), 4) if tp + fp else 1.0,
        "kappa": round(cohen_kappa([(r["verdict"], r["pred"]) for r in rows]), 4),
        "confusion": cm,
    }


def run_eval(candidate: str, cases: list[dict]) -> dict:
    rows = []
    t0 = time.perf_counter()
    for c in cases:
        out = review(c["text"], c["slice"], candidate)
        found = sorted({f["check"] for f in out["findings"]})
        rows.append({"id": c["id"], "slice": c["slice"], "verdict": c["verdict"],
                     "defects": c["defects"], "pred": out["verdict"], "found": found,
                     "ms": out["ms"], "findings": out["findings"]})
    wall = (time.perf_counter() - t0) * 1000
    by_slice = defaultdict(list)
    for r in rows:
        by_slice[r["slice"]].append(r)
    slices = [s for s in SLICES if s in by_slice] + sorted(set(by_slice) - set(SLICES))
    failures = [{"id": r["id"], "slice": r["slice"], "expected": r["defects"],
                 "found": r["found"], "missed": sorted(set(r["defects"]) - set(r["found"])),
                 "false_alarms": sorted(set(r["found"]) - set(r["defects"]))}
                for r in rows if set(r["defects"]) != set(r["found"])]
    return {
        "candidate": candidate,
        "overall": _metrics(rows),
        "slices": {s: _metrics(by_slice[s]) for s in slices},
        "failures": failures,
        "perf": {"wall_ms": round(wall, 2), "ms_per_doc": round(wall / len(rows), 3),
                 "model_tokens": 0},
    }


def stable(report: dict) -> dict:
    """The part of a report that must reproduce exactly (no timings)."""
    return {k: v for k, v in report.items() if k != "perf"}
