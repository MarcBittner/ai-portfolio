from __future__ import annotations

from collections import defaultdict
from typing import Any

from .build import build
from .data import CUSTOMERS
from .diagnose import diagnose, platform_feedback, risks
from .workflows import WORKFLOWS, run_workflow


def summarize(rows: list[dict]) -> dict[str, Any]:
    n = len(rows)
    passed = sum(r["pass"] for r in rows)
    unans = [r for r in rows if not r["answerable"]]
    by_kind: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        by_kind[r["kind"]].append(r["pass"])
    return {"n": n, "passed": passed, "accuracy": passed / n if n else 0.0,
            "stale": sum(r["cause"] == "stale_revision" for r in rows),
            "abstain_n": len(unans), "abstain_ok": sum(r["pass"] for r in unans),
            "by_kind": {k: {"n": len(v), "passed": sum(v)} for k, v in sorted(by_kind.items())}}


def iterate(cid: str) -> dict[str, Any]:
    c = CUSTOMERS[cid]
    built = build(c)
    rows = {wf: run_workflow(c, built["items"], wf) for wf in WORKFLOWS}
    scores = {wf: summarize(r) for wf, r in rows.items()}
    prev = {r["id"]: r["pass"] for r in rows["v2"]}
    regressions = [r["id"] for r in rows["v3"] if prev.get(r["id"]) and not r["pass"]]
    dx = {wf: diagnose(c, r) for wf, r in rows.items()}
    return {"customer": cid, "built": built, "rows": rows, "scores": scores, "regressions": regressions,
            "diagnosis": dx, "risks": risks(c, built)}


def everything() -> dict[str, Any]:
    per = {cid: iterate(cid) for cid in CUSTOMERS}
    total: dict[str, dict] = {}
    for wf in WORKFLOWS:
        rows = [r for p in per.values() for r in p["rows"][wf]]
        total[wf] = summarize(rows)
    feedback = platform_feedback({cid: p["diagnosis"]["v2"] for cid, p in per.items()})
    return {"per_customer": per, "total": total, "platform_feedback": feedback}
