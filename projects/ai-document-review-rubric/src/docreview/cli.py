"""`python -m docreview.cli eval --candidate rubric-v3-fast` exits 1 when the gate blocks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .candidates import BASELINE, CANDIDATES
from .data import load_cases
from .evaluate import run_eval, stable
from .gate import check_gate

REPORTS = Path(__file__).parent / "reports.json"


def table(report: dict) -> str:
    rows = [f"{'slice':<16}{'n':>3}{'verdict acc':>13}{'recall':>8}{'precision':>11}{'kappa':>7}"]
    for name, m in {**report["slices"], "overall": report["overall"]}.items():
        rows.append(f"{name:<16}{m['n']:>3}{m['verdict_accuracy']:>13.2f}{m['defect_recall']:>8.2f}"
                    f"{m['defect_precision']:>11.2f}{m['kappa']:>7.2f}")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="docreview")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ev = sub.add_parser("eval")
    ev.add_argument("--candidate", default=BASELINE, choices=sorted(CANDIDATES))
    ev.add_argument("--json", action="store_true")
    sub.add_parser("freeze", help="rewrite reports.json from the current code")
    args = ap.parse_args(argv)
    cases = load_cases()
    if args.cmd == "freeze":
        data = {c: stable(run_eval(c, cases)) for c in CANDIDATES}
        REPORTS.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        print(f"wrote {REPORTS}")
        return 0
    report = run_eval(args.candidate, cases)
    gate = check_gate(report, run_eval(BASELINE, cases))
    if args.json:
        print(json.dumps({"report": stable(report), "gate": gate}, indent=1))
    else:
        print(f"candidate {args.candidate}  ({len(cases)} cases)\n" + table(report))
        print("GATE PASS" if gate["passed"] else "GATE BLOCKED")
        for r in gate["reasons"]:
            print("  - " + r["message"])
    return 0 if gate["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
