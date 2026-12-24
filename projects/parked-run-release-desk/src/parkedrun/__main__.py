"""python -m parkedrun plan.json contracts.json runs.json [--window TIME] [--fix FINDING=OPTION ...]

Exit code 0: go. 1: hold. 2: something has to be checked by hand, or a file cannot be read.
"""

import argparse
import json
import sys
from pathlib import Path

from .desk import check


def main(argv=None):
    parser = argparse.ArgumentParser(prog="parkedrun", description="May this release go out while agent runs are open?")
    for name in ("plan", "contracts", "runs"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--window", help="when the apply starts, such as 2026-12-17T18:00:00Z (default: export time)")
    parser.add_argument("--fix", action="append", default=[], metavar="FINDING=OPTION")
    args = parser.parse_args(argv)
    try:
        files = [json.loads(path.read_text()) for path in (args.plan, args.contracts, args.runs)]
        report = check(*files, args.window, [tuple(f.rsplit("=", 1)) for f in args.fix], seconds=900)
    except (OSError, ValueError, LookupError, TypeError, AttributeError) as error:
        print(f"cannot check: {error}", file=sys.stderr)
        return 2
    print(report["headline"])
    print(report["because"])
    for finding in report["findings"]:
        if finding["open"]:
            new = ", ".join(finding["newRuns"])
            who = f"{len(finding['runs'])} open" + (f", new runs of {new}" if new else "")
            print(f"\n{finding['id']}  ({who})\n  at {finding['state']}: {finding['message']}")
            for option in finding["options"]:
                mark = "*" if option["option"] == finding["advice"] else " " if option["works"] else "x"
                print(f"  {mark} {option['option']}: {option['label']}. {option['still'] or option['cost']}")
    for line in report["unjudged"]:
        print(f"by hand: {line}")
    for number, step in enumerate(report["runbook"], 1):
        print(f"{number}. {step}")
    return {"go": 0, "hold": 1}.get(report["verdict"], 2)


if __name__ == "__main__":
    sys.exit(main())
