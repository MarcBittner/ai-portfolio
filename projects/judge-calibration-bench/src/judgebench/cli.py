import argparse
import json
import sys

from . import judges, report
from .runs import labelled_set


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="judgebench")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("report", help="print calibration, failure analysis, variance and task QA as JSON")
    g = sub.add_parser("gate", help="exit 1 if the judge may not score the benchmark")
    g.add_argument("judge", choices=list(report.JUDGE_NAMES))
    sub.add_parser("record", help="re-record the LLM judge verdicts through LLM_GATEWAY_URL")
    args = ap.parse_args(argv)
    if args.cmd == "report":
        print(json.dumps(report.full(), indent=2))
    elif args.cmd == "gate":
        out = report.gate(args.judge)
        print("PASS" if out["pass"] else "BLOCKED: " + "; ".join(out["reasons"]))
        return 0 if out["pass"] else 1
    else:
        judges.record(labelled_set())
        print(f"wrote {judges.RECORDED}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
