"""Kill a real worker process after every step of every case and check nothing is lost or done twice."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile

from .process import CASES, STEP_IDS
from .store import Store
from .supervisor import supervise

EXPECTED = {"clean": "pay", "overbilled": "hold", "wordy": "pay"}


async def run_eval(kill_points: tuple[str | None, ...] = (None, *STEP_IDS)) -> dict:
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(os.path.join(tmp, "eval.db"))
        slots = asyncio.Semaphore(3)

        async def one(case_id: str, kill_at: str | None) -> dict:
            async with slots:
                run_id = store.create_run(case_id, kill_at)
                await supervise(store, run_id, {"PACE": "0", "LLM_GATEWAY_URL": ""})
            run, effects = store.run(run_id), store.effects(run_id)
            kinds = [e["kind"] for e in effects]
            ok = (run["decision"] == EXPECTED[case_id] and kinds.count("email") == 1
                  and kinds.count("payment") == (1 if EXPECTED[case_id] == "pay" else 0)
                  and run["restarts"] == (1 if kill_at else 0))
            return {"case": case_id, "expect": EXPECTED[case_id], "kill_at": kill_at, "ok": ok}

        rows = await asyncio.gather(*(one(c, k) for c in CASES for k in kill_points))
    classes = {}
    for label, want in (("should pay", "pay"), ("should hold", "hold")):
        group = [r for r in rows if r["expect"] == want]
        classes[label] = {"passed": sum(r["ok"] for r in group), "total": len(group)}
    return {"passed": all(r["ok"] for r in rows), "classes": classes, "rows": rows}


if __name__ == "__main__":
    report = asyncio.run(run_eval())
    print(json.dumps(report["classes"], indent=1))
    for row in report["rows"]:
        if not row["ok"]:
            print("FAIL", row)
    sys.exit(0 if report["passed"] else 1)
