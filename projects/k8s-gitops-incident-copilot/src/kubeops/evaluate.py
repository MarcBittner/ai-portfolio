"""Offline eval over the 12 labelled incidents. `python -m kubeops.evaluate --check` is the regression gate."""
import json
import sys
from pathlib import Path

from kubeops.analyze import classify, correlate, prepare, slo
from kubeops.scenarios import INCIDENTS

BASELINE = Path(__file__).parent / "baseline.json"


def run() -> dict:
    rows, per = [], {}
    for inc in INCIDENTS:
        items, _ = prepare(inc)
        cause, _hits = classify(items)
        corr = correlate(items, cause, inc.service, inc.cluster)
        sev = slo(inc)["severity"]
        row = {"id": inc.id, "truth": inc.truth_cause, "cause": cause, "cause_ok": cause == inc.truth_cause,
               "truth_culprit": inc.truth_culprit, "culprit": corr["culprit"],
               "culprit_ok": corr["culprit"] == inc.truth_culprit, "severity": sev}
        rows.append(row)
        p = per.setdefault(inc.truth_cause, {"n": 0, "cause_ok": 0, "culprit_ok": 0})
        p["n"] += 1
        p["cause_ok"] += row["cause_ok"]
        p["culprit_ok"] += row["culprit_ok"]
    n = len(rows)
    return {"n": n, "per_class": per, "rows": rows,
            "overall": {"cause_accuracy": sum(r["cause_ok"] for r in rows) / n,
                        "culprit_accuracy": sum(r["culprit_ok"] for r in rows) / n,
                        "decoy_blamed": sum(1 for r in rows if r["culprit"] and r["culprit"] != r["truth_culprit"])}}


def load_baseline() -> dict:
    return json.loads(BASELINE.read_text())


def check(result: dict, base: dict) -> list[str]:
    fails = []
    for k in ("cause_accuracy", "culprit_accuracy"):
        if result["overall"][k] < base["overall"][k]:
            fails.append(f"{k} {result['overall'][k]:.3f} < baseline {base['overall'][k]:.3f}")
    if result["overall"]["decoy_blamed"] > base["overall"]["decoy_blamed"]:
        fails.append("a decoy change was blamed")
    return fails


if __name__ == "__main__":
    res = run()
    print(f"{'class':24} n  cause  culprit")
    for c, p in sorted(res["per_class"].items()):
        print(f"{c:24} {p['n']}  {p['cause_ok']}/{p['n']}    {p['culprit_ok']}/{p['n']}")
    print(res["overall"])
    if "--check" in sys.argv:
        bad = check(res, load_baseline())
        print("GATE:", "FAIL " + "; ".join(bad) if bad else "PASS")
        sys.exit(1 if bad else 0)
    if "--write-baseline" in sys.argv:
        BASELINE.write_text(json.dumps({"overall": res["overall"]}, indent=1))
