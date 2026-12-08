"""Command line: run a candidate through the harness; exit 1 when the regression gate blocks it."""

import argparse
import json
import sys

from clinical_eval.candidates import BASELINE, CANDIDATES
from clinical_eval.data import build_dataset
from clinical_eval.evaluate import run_with_gate
from clinical_eval.graders import JUDGES, GraderNotCalibrated


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="clinical-eval")
    ap.add_argument("--candidate", default=BASELINE, choices=sorted(CANDIDATES))
    ap.add_argument("--judge", default="rubric-judge", choices=JUDGES)
    ap.add_argument(
        "--keep-cues", action="store_true", help="skip de-cuing (shows how leaks inflate a score)"
    )
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        report = run_with_gate(build_dataset(), args.candidate, args.judge, not args.keep_cues)
    except GraderNotCalibrated as e:
        print(f"BLOCKED: {e}", file=sys.stderr)
        return 2
    gate = report["gate"]
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        g = report["grader"]
        print(
            f"{report['candidate']}  overall {report['overall']['score']:.3f}  grounded "
            f"{report['overall']['grounded']:.3f}  grader error rate {g['error_rate']:.1%} (n={g['n']})"
        )
        for name, s in report["slices"].items():
            print(f"  {name:<11} score {s['score']:.3f}  n={s['n']}")
        print(
            f"gate vs {gate['baseline']}: {'PASS' if gate['passed'] else 'BLOCKED'}"
            + ("" if gate["passed"] else f" on {', '.join(gate['failing_slices'])}")
        )
    return 0 if gate["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
