"""Scores the offline paths only (analysis and guard). It does not score the live model."""
import sys

from . import domain, kit


def run() -> dict:
    classes: dict[str, list[bool]] = {"analysis": [], "guard": [], "rule planner": []}
    rows = []
    for name, inp, expect_ok in domain.EVAL_ANALYZE:
        got = domain.analyze(domain.normalize(inp))["ok"]
        classes["analysis"].append(got == expect_ok)
        rows.append({"class": "analysis", "case": name, "expected": "ok" if expect_ok else "flagged",
                     "got": "ok" if got else "flagged", "pass": got == expect_ok})
    for name, inp, prop, expect_pass in domain.EVAL_GUARD:
        i = domain.normalize(inp)
        res = kit.judge(i, domain.parse(prop, i, strict=False))
        got = res["verdict"] == "passed"
        classes["guard"].append(got == expect_pass)
        rows.append({"class": "guard", "case": name, "expected": "passed" if expect_pass else "blocked",
                     "got": res["verdict"], "pass": got == expect_pass})
    for sc in domain.SCENARIOS:
        i = domain.normalize(sc["inp"])
        res = kit.judge(i, domain.rule_proposal(i))
        good = res["verdict"] == "passed" and res["after"]["ok"]
        classes["rule planner"].append(good)
        rows.append({"class": "rule planner", "case": sc["label"], "expected": "passed",
                     "got": res["verdict"], "pass": good})
    summary = {k: {"n": len(v), "pass": sum(v)} for k, v in classes.items()}
    return {"summary": summary, "rows": rows, "ok": all(s["n"] == s["pass"] for s in summary.values())}


if __name__ == "__main__":
    rep = run()
    for k, s in rep["summary"].items():
        print(f"{k:14} {s['pass']}/{s['n']}")
    for r in rep["rows"]:
        if not r["pass"]:
            print("FAIL", r["class"], r["case"], r["expected"], r["got"])
    sys.exit(0 if rep["ok"] else 1)
