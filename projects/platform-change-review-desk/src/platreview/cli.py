"""Pipeline step: `python -m platreview.cli plan.json`. Exit 0 merge or review, 1 blocked, 2 unreadable plan."""

from __future__ import annotations

import json
import sys

from .review import BadPlan, review


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m platreview.cli plan.json", file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8") as handle:
            result = review(json.load(handle))
    except (OSError, ValueError, BadPlan) as error:
        print(f"cannot read the plan: {error}", file=sys.stderr)
        return 2
    print(result["comment"])
    return 1 if result["verdict"] == "blocked" else 0


if __name__ == "__main__":
    sys.exit(main())
