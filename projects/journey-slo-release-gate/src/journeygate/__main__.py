"""Pipeline entry point: `python -m journeygate gate evidence.json` exits 1 on a block."""

import argparse
import json
import sys

from . import exports, gate, spec


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="journeygate")
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("gate", help="evaluate release evidence")
    g.add_argument("evidence", help="JSON: candidate, baseline, budget_remaining_percent")
    sub.add_parser("dynatrace", help="print the SLO settings objects")
    args = parser.parse_args(argv)
    if args.command == "dynatrace":
        print(json.dumps(exports.dynatrace_slos(), indent=2))
        return 0
    with open(args.evidence) as f:
        e = json.load(f)
    result = gate.evaluate(e["candidate"], e["baseline"],
                           e["budget_remaining_percent"], spec.load()["release_gate"])
    for c in result["checks"]:
        print(f"{'PASS' if c['ok'] else 'FAIL'}  {c['name']}: {c['detail']}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
