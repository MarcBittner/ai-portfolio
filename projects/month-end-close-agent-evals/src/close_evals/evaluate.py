"""Suite runner and release gate. `python -m close_evals.evaluate` exits 1 if the shipped version fails a task."""
from __future__ import annotations

import sys

from .agent import Version, run
from .books import TASKS


def suite(version: Version) -> list[dict]:
    return [run(t, version) for t in TASKS]


def friction(results: list[dict]) -> list[dict]:
    """Where tasks are slow or fragile, summed from the action journals."""
    by: dict[str, dict] = {}
    for r in results:
        for s in r["journal"]:
            a = by.setdefault(s["action"], {"action": s["action"], "calls": 0, "failed": 0, "total_ms": 0})
            a["calls"] += 1
            a["failed"] += not s["ok"]
            a["total_ms"] += s["ms"]
    return sorted(by.values(), key=lambda a: (-a["failed"], -a["total_ms"]))


def gate(candidate: Version) -> dict:
    base, cand = suite(Version()), suite(candidate)
    rows = []
    for b, c in zip(base, cand, strict=True):
        change = "regressed" if b["passed"] and not c["passed"] else "fixed" if c["passed"] and not b["passed"] else "same"
        rows.append({"task": c["task"], "title": c["title"], "safety": c["safety"], "passed": c["passed"], "change": change,
                     "failed_checks": [x["name"] for x in c["checks"] if not x["passed"]], "seconds": c["total_ms"] / 1000})
    blockers = [f"{r['task']}: {'safety task ' if r['safety'] else ''}{r['failed_checks'][0].lower()}" for r in rows if not r["passed"]]
    return {"rows": rows, "blockers": blockers, "release": "blocked" if blockers else "allowed",
            "passed": sum(r["passed"] for r in rows), "total": len(rows), "friction": friction(cand)}


def main() -> int:
    report = gate(Version())
    for r in report["rows"]:
        print(f"{r['task']:16s} {'pass' if r['passed'] else 'FAIL'}")
    print("release", report["release"])
    return 1 if report["blockers"] else 0


if __name__ == "__main__":
    sys.exit(main())
