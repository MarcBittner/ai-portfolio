from __future__ import annotations

import re
from typing import Any

from .checks import CHECKS, MAX_SCORE, WEIGHT, verdict_for

ORDER = {"critical": 0, "high": 1, "medium": 2}


def review(rfc: dict[str, Any]) -> dict[str, Any]:
    design, notes = rfc["design"], rfc.get("notes", [])
    results, failed = [], []
    lost = 0
    for c in CHECKS:
        ok, detail, evidence = c.fn(design)
        row = {"id": c.id, "title": c.title, "severity": c.severity, "ok": ok, "detail": detail,
               "evidence": evidence, "contradicts": []}
        if not ok:
            failed.append(c.id)
            lost += WEIGHT[c.severity]
            pattern = re.compile(c.claim, re.I)
            row["contradicts"] = [n for n in notes if pattern.search(n["text"])]
            row["question"] = c.question
        results.append(row)
    failed.sort(key=lambda i: ORDER[next(c.severity for c in CHECKS if c.id == i)])
    by_id = {r["id"]: r for r in results}
    signoffs = {"Security architect": "key service: always required"}
    for i in failed:
        c = next(c for c in CHECKS if c.id == i)
        signoffs.setdefault(c.signoff, f"{c.id} failed")
    return {
        "id": rfc["id"], "title": rfc["title"], "verdict": verdict_for(failed),
        "score": round(100 * (MAX_SCORE - lost) / MAX_SCORE), "failed": failed,
        "findings": [by_id[i] for i in failed],
        "passed": [r["id"] for r in results if r["ok"]],
        "signoffs": [{"who": k, "why": v} for k, v in signoffs.items()],
        "questions": [{"check": i, "text": by_id[i]["question"]} for i in failed],
        "contradictions": sum(len(by_id[i]["contradicts"]) for i in failed),
    }


def deterministic_summary(r: dict[str, Any]) -> str:
    if not r["failed"]:
        return f"{r['verdict']}. Score {r['score']}/100, no findings."
    top = r["findings"][0]
    n_crit = sum(1 for f in r["findings"] if f["severity"] == "critical")
    return (f"{r['verdict']}. Score {r['score']}/100, {len(r['failed'])} findings "
            f"({n_crit} critical). First to close: {top['title'].lower()}.")
