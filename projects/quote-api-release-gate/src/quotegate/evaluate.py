"""Run every labelled change through the gate: python -m quotegate.evaluate"""

from __future__ import annotations

import json
import sys

from .changes import CHANGES
from .gate import Gate
from .stack import Stack


def evaluate(gate: Gate) -> dict:
    rows = []
    for change in CHANGES:
        got = gate.run(change)["verdict"]
        row = {"change": change.id, "expected": change.expect, "got": got,
               "ok": got == change.expect}
        if change.rule_fix:
            row["rule_fix_passes"] = gate.run(change, change.rule_fix)["verdict"] == "pass"
        rows.append(row)
    return {"rows": rows, "correct": sum(r["ok"] for r in rows), "total": len(rows),
            "ok": all(r["ok"] and r.get("rule_fix_passes", True) for r in rows)}


def main() -> int:
    stack = Stack()
    stack.start()
    try:
        report = evaluate(Gate(stack))
    finally:
        stack.stop()
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
