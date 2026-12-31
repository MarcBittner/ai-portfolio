"""Pipeline gate: python -m cutgate template.json exits 1 when a blocker stands, 2 when it cannot read."""

import json
import sys

from .model import BadTemplate
from .rules import report


def main(argv):
    if len(argv) != 1:
        print("usage: python -m cutgate template.json", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as handle:
            result = report(json.load(handle))
    except (OSError, ValueError, BadTemplate, RecursionError) as error:
        print(f"cannot check: {error}", file=sys.stderr)
        return 2
    for f in result["findings"]:
        print(f"{f['severity']:7} {f['resource']}: {f['problem']}")
    print(f"{result['verdict']}: {result['blockers']} blockers, {result['warnings']} warnings")
    return 1 if result["blockers"] else 0


sys.exit(main(sys.argv[1:])) if __name__ == "__main__" else None
