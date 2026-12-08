"""`python -m eligibility_lab eval --candidate retrieval-v2`: exits 1 when the gate blocks."""

import argparse
import json
import sys
from pathlib import Path

from . import evaluate as ev
from .classifiers import PRESETS
from .data import BASE_CASES

STORED = Path(__file__).resolve().parents[2] / "reports" / "baseline-retrieval-v2.json"


def build_report(candidate: str) -> tuple[dict, dict]:
    cases = list(BASE_CASES)
    rep = ev.run(cases, PRESETS[candidate])
    prod = ev.run(cases, PRESETS[ev.PRODUCTION])
    return rep, ev.gate(rep, prod, ev.label_quality(cases))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="eligibility_lab")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("eval", help="run a candidate on the base set and apply the ship gate")
    e.add_argument("--candidate", default="retrieval-v2", choices=list(PRESETS))
    e.add_argument("--json", action="store_true")
    sub.add_parser("write-baseline", help="refresh reports/baseline-retrieval-v2.json")
    a = ap.parse_args(argv)
    if a.cmd == "write-baseline":
        rep, _ = build_report("retrieval-v2")
        STORED.write_text(json.dumps(ev.stable(rep), indent=1, sort_keys=True) + "\n")
        print(f"wrote {STORED}")
        return 0
    rep, g = build_report(a.candidate)
    if a.json:
        print(json.dumps({"accuracy": rep["accuracy"], "gate": g}, indent=1))
    else:
        print(f"{rep['candidate']}: accuracy {rep['accuracy']:.1%}, macro-F1 {rep['macro_f1']:.3f}, "
              f"ineligible approved {rep['false_eligible']['count']}/{rep['false_eligible']['of']}")
        for c in g["checks"]:
            print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['name']}: {c['detail']}")
        print("GATE " + ("PASSED: safe to ship" if g["passed"] else
                         "BLOCKED: " + ", ".join(g["failing_slices"] or ["see checks"])))
    return 0 if g["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
