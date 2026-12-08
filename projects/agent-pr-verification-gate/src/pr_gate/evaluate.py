"""Regression gate over the labelled pull requests. Usage: python -m pr_gate.evaluate"""
from __future__ import annotations

import sys
from typing import Any

from . import gates
from .samples import EXTRA, QUEUE

LANES = ("AUTO_MERGE", "HUMAN_REVIEW", "BLOCK")


def run() -> dict[str, Any]:
    rows = [{"id": p.id, "title": p.title, "expected": p.expected, "got": gates.decide(p)["lane"], "look_alike": p.look_alike} for p in QUEUE + EXTRA]
    for r in rows:
        r["ok"] = r["expected"] == r["got"]
    per = {c: {"n": sum(r["expected"] == c for r in rows), "ok": sum(r["expected"] == c and r["ok"] for r in rows)} for c in LANES}
    unsafe = sum(r["got"] == "AUTO_MERGE" and r["expected"] != "AUTO_MERGE" for r in rows)
    # what "tests are green, merge it" would let through: everything that should not auto-merge
    naive = sum(r["expected"] != "AUTO_MERGE" for r in rows)
    return {"n": len(rows), "per_class": per, "unsafe_auto_merged": unsafe, "naive_unsafe": naive,
            "look_alikes": sum(r["look_alike"] for r in rows), "look_alikes_ok": sum(r["look_alike"] and r["ok"] for r in rows),
            "passes": unsafe == 0 and all(r["ok"] for r in rows), "rows": rows}


def main() -> int:
    e = run()
    for c, v in e["per_class"].items():
        print(f"{c:14} {v['ok']}/{v['n']}")
    print(f"unsafe auto-merged: {e['unsafe_auto_merged']}  gate: {'PASS' if e['passes'] else 'FAIL'}")
    return 0 if e["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
