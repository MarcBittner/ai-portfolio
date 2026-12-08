"""CI entry point: run a candidate and exit 1 when the regression gate blocks it, 2 when the judge is uncalibrated."""

import argparse
import json
import sys

from evalarch.candidates import BASELINE, CANDIDATES
from evalarch.generate import build_dataset
from evalarch.harness import run_gated
from evalarch.judges import JUDGES, JudgeUncalibrated


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="evalarch")
    ap.add_argument("--candidate", default=BASELINE, choices=sorted(CANDIDATES))
    ap.add_argument("--judge", default="rubric", choices=JUDGES)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        rep = run_gated(a.candidate, build_dataset(a.seed), a.judge)
    except JudgeUncalibrated as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    g = rep["gate"]
    if a.json:
        print(json.dumps({k: v for k, v in rep.items() if k != "cases"}, indent=2))
    else:
        cal = rep["judge_calibration"]
        print(f"{rep['candidate']}  pass {rep['overall']['rate']:.1%} ({rep['overall']['passed']}/{rep['n']})  dataset {rep['dataset_hash'][:12]}"
              f"  judge {a.judge}: agreement {cal['agreement']:.1%} kappa {cal['kappa']}")
        for name, s in rep["slices"].items():
            print(f"  {name:<14}{s['rate']:.0%}  ({s['passed']}/{s['n']})  95% CI {s['ci95'][0]:.2f}-{s['ci95'][1]:.2f}")
        print(f"gate vs {g['baseline']}: {'PASS' if g['passed'] else 'BLOCKED on ' + ', '.join(g['failing_slices'])}")
        for r in g["reasons"]:
            print(f"  - {r['text']}")
    return 0 if g["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
