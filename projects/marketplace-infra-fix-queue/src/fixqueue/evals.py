"""Labelled cases, run against the same code the page uses. `python -m fixqueue.evals` exits 1 on any miss."""

from __future__ import annotations

from . import engine, llm
from .estate import sample


def _healthy() -> dict:
    estate = sample()
    for fix in engine.FIXES:
        for section, values in fix.repair.items():
            estate[section].update(values)
    return estate


def detection() -> list[bool]:
    results = []
    for fix in engine.FIXES:
        only = _healthy()
        for section, values in fix.repair.items():
            for key in values:
                only[section][key] = sample()[section][key]
        results.append([f["id"] for f in engine.findings(only, "normal")] == [fix.id])
    results.append(engine.findings(_healthy(), "normal") == [])
    return results


def cuts() -> list[bool]:
    fixed = _healthy()
    cases = [("drop-standby", "normal", False), ("drop-standby", "peak", False), ("one-api-task", "normal", False),
             ("one-api-task", "peak", False), ("smaller-ci", "normal", True), ("smaller-ci", "peak", True)]
    return [engine.judge_cut(c, fixed, s)["allowed"] is want for c, s, want in cases]


def plans() -> list[bool]:
    results = []
    for season in ("normal", "peak"):
        for days in (3, 5, 10, 20):
            plan = engine.plan(sample(), season, days)
            ids = [f["id"] for f in plan]
            ordered = all(n in ids[: ids.index(f["id"])] for f in plan for n in f["needs"])
            results.append(len(plan) <= 5 and sum(f["days"] for f in plan) <= days and ordered)
    return results


def number_check() -> list[bool]:
    facts = "Connections peak at 87% of the limit. 38,000 GB a month."
    cases = [("Connections peak at 87% of the limit.", True), ("Traffic is 38000 GB.", True),
             ("This will save $5000.", False), ("Uptime rises to 99.99%.", False), ("", False)]
    return [llm.grounded(text, facts) is want for text, want in cases]


def run() -> list[dict]:
    suites = [("Problem detection", detection), ("Risky cost cuts judged", cuts),
              ("Plans fit the days and order", plans), ("Model number check", number_check)]
    return [{"check": name, "passed": sum(r), "total": len(r)} for name, r in ((n, f()) for n, f in suites)]


if __name__ == "__main__":
    rows = run()
    for row in rows:
        print(f"{row['check']:32} {row['passed']}/{row['total']}")
    raise SystemExit(any(r["passed"] != r["total"] for r in rows))
