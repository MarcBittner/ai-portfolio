"""Command line: run a candidate over the eval dataset; exit 1 when the regression gate blocks it."""

import argparse
import json
import sys

from trace_eval.agents import BASELINE, CANDIDATES
from trace_eval.api import production
from trace_eval.data import build_pool, golden
from trace_eval.evaluate import run_with_gate
from trace_eval.judges import JUDGES, JudgeNotCalibrated, require_calibrated
from trace_eval.patterns import mine


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="trace-eval")
    ap.add_argument("--candidate", default=BASELINE, choices=sorted(CANDIDATES))
    ap.add_argument("--judge", default="rule-judge", choices=JUDGES)
    ap.add_argument("--golden-only", action="store_true", help="skip the cases mined from production traces")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        require_calibrated(args.judge)
    except JudgeNotCalibrated as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    cases = golden(build_pool())
    if not args.golden_only:
        by_id = {c["id"]: c for c in build_pool()}
        have = {c["id"] for c in cases}
        for p in mine(production()):
            cases += [{**by_id[i], "origin": f"pattern:{p['mode']}"} for i in p["case_ids"] if i not in have]
    report = run_with_gate(cases, args.candidate, args.judge)
    g = report["gate"]
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"{report['candidate']}  pass {report['pass_rate']:.1%} on {report['n']} cases  "
            f"{report['avg_latency_ms']} ms  ${report['avg_cost_usd']}/trace"
        )
        for name, s in report["slices"].items():
            print(f"  {name:<15} {s['pass_rate']:.0%}  n={s['n']}")
        print(
            f"gate vs {g['baseline']}: " + ("PASS" if g["passed"] else "BLOCKED: " + "; ".join(g["reasons"]))
        )
    return 0 if g["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
