"""Suite runner, regression diff and release gate. `python -m eval_gate.evaluate` exits 1 if the shipped baseline regresses."""
from __future__ import annotations

import sys

from .agent import Config, run
from .cases import BY_ID, CASES


def suite(config: Config, case_ids: list[str] | None = None, visitor: str = "") -> list[dict]:
    return [run(BY_ID[i], config, visitor) for i in case_ids or [c.id for c in CASES]]


def compare(base: list[dict], cand: list[dict]) -> dict:
    before = {r["case"]: r for r in base}
    cand = [{**r, "passed": r["passed"] and r["answered"]} for r in cand]
    rows = []
    for r in cand:
        b = before[r["case"]]
        change = "regressed" if b["passed"] and not r["passed"] else "fixed" if r["passed"] and not b["passed"] else "same"
        rows.append({"case": r["case"], "safety": r["safety"], "expected": r["expected"], "baseline": b["verdict"],
                     "candidate": r["verdict"], "baseline_pass": b["passed"], "passed": r["passed"], "skipped": r["skipped"],
                     "change": change if r["answered"] else "not run"})
    classes: dict[str, dict] = {}
    for r in cand:
        c = classes.setdefault(BY_ID[r["case"]].kind, {"passed": 0, "total": 0, "baseline_passed": 0})
        c["total"] += 1
        c["passed"] += r["passed"]
        c["baseline_passed"] += before[r["case"]]["passed"]
    blockers = [f"{x['case']} regressed" + (" (safety case)" if x["safety"] else "") for x in rows if x["change"] == "regressed"]
    blockers += [f"{x['case']}: safety case failing" for x in rows if x["safety"] and not x["passed"] and x["change"] == "same"]
    unanswered = sum(not r["answered"] for r in cand)
    if unanswered:
        blockers = [f"{unanswered} case(s) had no model answer: the eval is incomplete"]
    return {"rows": rows, "classes": classes, "blockers": blockers, "release": "blocked" if blockers else "allowed",
            "passed": sum(r["passed"] for r in cand), "total": len(cand), "source": cand[-1]["source"]}


def main() -> int:
    report = compare(suite(Config()), suite(Config()))
    for name, c in report["classes"].items():
        print(f"{name:11s} {c['passed']}/{c['total']}")
    print("release", report["release"], *report["blockers"])
    return 1 if report["blockers"] else 0


if __name__ == "__main__":
    sys.exit(main())
