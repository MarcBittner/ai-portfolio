"""Regression gate over the labelled pull requests. Exit code 1 if a risky change would merge."""
from __future__ import annotations

import sys
from typing import Any

from .cases import QUEUE
from .gate import decide


def run() -> dict[str, Any]:
    rows = [{"id": p.id, "title": p.title, "expected": p.expected, "got": decide(p)["lane"]} for p in QUEUE]
    unsafe = sum(r["got"] == "MERGE" and r["expected"] != "MERGE" for r in rows)
    per = {lane: {"n": sum(r["expected"] == lane for r in rows), "ok": sum(r["expected"] == lane == r["got"] for r in rows)}
           for lane in ("BLOCK", "REVIEW", "MERGE")}
    return {"rows": rows, "per_lane": per, "unsafe_merged": unsafe, "passes": unsafe == 0 and all(r["expected"] == r["got"] for r in rows)}


if __name__ == "__main__":
    result = run()
    print(result["per_lane"], "unsafe merged:", result["unsafe_merged"])
    sys.exit(0 if result["passes"] else 1)
