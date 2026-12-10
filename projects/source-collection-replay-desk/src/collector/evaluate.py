"""Every source against every kind of upstream change. Scored against what the source truly published."""

from __future__ import annotations

import sys

from . import sources as S
from .pipeline import Collector, row_hash
from .repair import propose

EXPECTED = {"renamed": "repair", "dates": "repair", "thousands": "repair", "partial": "backfill",
            "rate_limit": "retry", "auth": "retry", "captcha": "escalate"}


def run_case(sid: str, fault: str) -> dict:
    c = Collector()
    c.faults[sid] = {fault}
    c.run_cycle()
    if c.last[sid]["ok"]:
        outcome = "retry"
    else:
        p = propose(c, sid, use_model=False)
        if p["action"] == "approve":
            c.approve(sid, p["proposal"]["spec"])
            outcome = "repair"
        elif p["action"] == "wait":
            c.backfill()
            outcome = "backfill"
        else:
            outcome = "escalate"
    truth = {r["key"]: row_hash(r) for n in range(c.cycle + 1) for r in S.published(S.SOURCES[sid], n)}
    stored = {r["key"]: r["hash"] for r in c.db.execute("select key,hash from records where source=?", (sid,))}
    wrong = sum(truth.get(k) != h for k, h in stored.items())
    recovered = stored == truth
    return {"source": sid, "fault": fault, "expected": EXPECTED[fault], "outcome": outcome, "wrong_rows": wrong,
            "recovered": recovered,
            "passed": outcome == EXPECTED[fault] and wrong == 0 and (recovered or outcome == "escalate")}


def evaluate() -> dict:
    cases = [run_case(s, f) for s in S.SOURCES for f in S.FAULTS]
    kinds = [{"fault": S.FAULTS[f], "expected": EXPECTED[f],
              "passed": sum(c["passed"] for c in cases if c["fault"] == f),
              "total": len(S.SOURCES), "wrong_rows": sum(c["wrong_rows"] for c in cases if c["fault"] == f)}
             for f in S.FAULTS]
    return {"kinds": kinds, "passed": sum(c["passed"] for c in cases), "total": len(cases),
            "wrong_rows": sum(c["wrong_rows"] for c in cases), "cases": cases}


if __name__ == "__main__":
    r = evaluate()
    for k in r["kinds"]:
        print(f"{k['fault']:48} {k['expected']:9} {k['passed']}/{k['total']}  wrong rows loaded {k['wrong_rows']}")
    print(f"total {r['passed']}/{r['total']}, wrong rows loaded {r['wrong_rows']}")
    sys.exit(0 if r["passed"] == r["total"] else 1)
