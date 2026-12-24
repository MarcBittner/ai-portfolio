"""CI gate: exit 1 when any audit path fails or cannot be verified, 2 when the plan is unreadable."""

from __future__ import annotations

import argparse
import json
import sys

from .engine import Settings, trace
from .facts import PlanError, extract


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m auditpath.cli", description=__doc__)
    parser.add_argument("plan", help="output of terraform show -json")
    parser.add_argument("--principal", default="platform-admin")
    parser.add_argument("--required-days", type=int, default=2190)
    args = parser.parse_args(argv)
    try:
        with open(args.plan, encoding="utf-8") as handle:
            facts = extract(json.load(handle))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"cannot read the plan: {exc}", file=sys.stderr)
        return 2
    settings = Settings(principal=args.principal, required_days=args.required_days)
    try:
        result = trace(facts, settings)
    except PlanError as exc:
        print(exc, file=sys.stderr)
        return 2
    if result["principal"] != args.principal:
        print(f"no role named {args.principal} in the plan", file=sys.stderr)
        return 2
    print(result["verdict"]["headline"])
    for row in result["rows"]:
        for column, cell in row["cells"].items():
            if cell["status"] != "pass":
                print(f"{cell['status'].upper()}  {row['id']}  {column}: {cell['why']}")
    return 0 if result["verdict"]["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
