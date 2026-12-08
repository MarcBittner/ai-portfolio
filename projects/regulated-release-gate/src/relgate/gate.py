"""CI entry point: `python -m relgate.gate change.json --env prod`. Exit 1 when the change is blocked."""

from __future__ import annotations

import argparse
import json
import sys

from .policies import PlanError, evaluate_change


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("change", help="JSON file with plan, description, scope, rollback, migration")
    ap.add_argument("--env", default="prod", choices=["staging", "prod"])
    args = ap.parse_args(argv)
    try:
        with open(args.change) as fh:
            result = evaluate_change(json.load(fh), args.env)
    except (OSError, ValueError, PlanError) as exc:
        print(f"gate could not read the change: {exc}", file=sys.stderr)
        return 2
    for f in result["findings"]:
        print(f"{f['severity'].upper():5} {f['rule']:9} {f['address']}: {f['title']}")
    print(f"{'BLOCKED' if result['blocked'] else 'PASS'}; approvals needed: {', '.join(result['required_approvals'])}")
    return 1 if result["blocked"] else 0


if __name__ == "__main__":
    sys.exit(main())
