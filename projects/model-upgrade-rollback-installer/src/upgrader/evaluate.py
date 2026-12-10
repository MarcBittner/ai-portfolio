"""Labelled runs: each environment and fault with the outcome it must have."""

from __future__ import annotations

from .upgrade import run

CASES = [
    ("regional", "none", False, "rolled back"),
    ("regional", "none", True, "upgraded"),
    ("academic", "none", False, "upgraded"),
    ("network", "none", False, "upgraded"),
    ("behind", "none", False, "blocked"),
    ("academic", "tampered", False, "blocked"),
    ("academic", "destructive", False, "blocked"),
    ("academic", "not_ready", False, "rolled back"),
    ("academic", "slow", False, "rolled back"),
]


def evaluate() -> dict:
    rows = []
    for site, fault, unit_map, expected in CASES:
        r = run(site, fault, unit_map, approver="eval")
        # Anything that did not upgrade must leave the database byte for byte as it was.
        ok = r["outcome"] == expected and (r["restored"] or expected == "upgraded")
        rows.append({"site": site, "fault": fault, "unit_map": unit_map, "expected": expected, "got": r["outcome"], "restored": r["restored"], "ok": ok})
    classes = {}
    for row in rows:
        c = classes.setdefault(row["expected"], {"passed": 0, "total": 0})
        c["total"] += 1
        c["passed"] += row["ok"]
    return {"rows": rows, "classes": classes, "passed": all(r["ok"] for r in rows)}


if __name__ == "__main__":
    report = evaluate()
    for name, c in report["classes"].items():
        print(f"{name:12} {c['passed']}/{c['total']}")
    raise SystemExit(0 if report["passed"] else 1)
