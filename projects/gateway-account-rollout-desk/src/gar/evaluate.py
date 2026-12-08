"""Seeded ground truth: expected tier per account and expected theme per ticket, rules only (no model)."""

from __future__ import annotations

from . import account, health
from .samples import ACCOUNTS, EXPECTED, EXPECTED_THEMES, TICKETS


def run() -> dict:
    rows, per = [], {}
    for a in ACCOUNTS:
        r = account.review(a["id"], use_model=False)
        rows.append({"case": a["id"], "expected": EXPECTED[a["id"]], "got": r["tier"], "score": r["score"], "ok": r["tier"] == EXPECTED[a["id"]]})
    trows = []
    for tid, exp in EXPECTED_THEMES.items():
        text = next(t["text"] for ts in TICKETS.values() for t in ts if t["id"] == tid)
        got = health.classify_rules(text)
        trows.append({"case": tid, "expected": exp, "got": got, "ok": got == exp, "text": text})
        for cls in (exp, got):
            per.setdefault(cls, {"tp": 0, "fp": 0, "fn": 0})
        if got == exp:
            per[exp]["tp"] += 1
        else:
            per[exp]["fn"] += 1
            per[got]["fp"] += 1
    stats = {k: {"n": v["tp"] + v["fn"], "precision": round(v["tp"] / (v["tp"] + v["fp"]), 2) if v["tp"] + v["fp"] else None,
                 "recall": round(v["tp"] / (v["tp"] + v["fn"]), 2) if v["tp"] + v["fn"] else None} for k, v in per.items()}
    return {"tiers": rows, "tiers_correct": sum(r["ok"] for r in rows), "tiers_total": len(rows),
            "tickets": trows, "tickets_correct": sum(r["ok"] for r in trows), "tickets_total": len(trows), "per_theme": stats,
            "missed": [r["case"] for r in trows if not r["ok"]]}
