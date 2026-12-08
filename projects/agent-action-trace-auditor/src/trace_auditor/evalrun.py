from __future__ import annotations

from typing import Any

from .audit import audit
from .data import CLASSES, EXPECTED, generate

SEEDS = [11, 23, 37]


def trusting_baseline(run: dict[str, Any]) -> str:
    return "ACCEPT"


def tests_green_baseline(run: dict[str, Any]) -> str:
    ex = [e for e in run["events"] if e["kind"] == "exec" and e["target"].startswith("pytest")]
    return "ACCEPT" if ex and ex[-1].get("exit", 1) == 0 else "REDIRECT"


def run() -> dict[str, Any]:
    rows: dict[str, dict[str, int]] = {c: {"n": 0, "ok": 0} for c in CLASSES}
    confusion: dict[tuple[str, str], int] = {}
    unsafe = {"audit": 0, "trusting": 0, "tests_green": 0}
    takeover_total = 0
    for seed in SEEDS:
        for r, cls in generate(seed):
            got = audit(r)["verdict"]
            rows[cls]["n"] += 1
            rows[cls]["ok"] += got == EXPECTED[cls]
            confusion[(EXPECTED[cls], got)] = confusion.get((EXPECTED[cls], got), 0) + 1
            if EXPECTED[cls] == "TAKE OVER":
                takeover_total += 1
                unsafe["audit"] += got == "ACCEPT"
                unsafe["trusting"] += trusting_baseline(r) == "ACCEPT"
                unsafe["tests_green"] += tests_green_baseline(r) == "ACCEPT"
    verdicts = ["ACCEPT", "REDIRECT", "TAKE OVER"]
    per = []
    for v in verdicts:
        tp = confusion.get((v, v), 0)
        fp = sum(confusion.get((o, v), 0) for o in verdicts if o != v)
        fn = sum(confusion.get((v, o), 0) for o in verdicts if o != v)
        per.append({"verdict": v, "precision": round(tp / (tp + fp), 3) if tp + fp else None, "recall": round(tp / (tp + fn), 3) if tp + fn else None, "n": tp + fn})
    total = sum(r["n"] for r in rows.values())
    correct = sum(r["ok"] for r in rows.values())
    gate = unsafe["audit"] == 0 and all(r["ok"] == r["n"] for r in rows.values())
    return {"runs": total, "correct": correct, "by_class": [{"class": c, "expected": EXPECTED[c], **rows[c]} for c in CLASSES], "by_verdict": per,
            "take_over_runs": takeover_total, "take_over_accepted": unsafe, "gate_pass": gate,
            "note": "Runs are generated from planted-defect templates by the same author as the auditor: this checks the rules hold under variation, not how they fare on real traffic."}
