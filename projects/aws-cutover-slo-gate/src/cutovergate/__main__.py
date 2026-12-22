"""Pipeline step: exit 0 to proceed, 1 to stop the release, so a CI job can gate on the same rules as the page."""

import argparse
import sys

from . import canary
from .services import SERVICES, STEPS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cutovergate")
    parser.add_argument("--service", required=True, choices=sorted(SERVICES))
    parser.add_argument("--weight", required=True, type=int, choices=STEPS)
    parser.add_argument("--fixed", action="store_true")
    args = parser.parse_args(argv)
    result = canary.run(SERVICES[args.service], args.weight, args.fixed)
    print(f"{result['decision']}: {result['reason']}")
    return 0 if result["decision"] == "PROCEED" else 1


if __name__ == "__main__":
    sys.exit(main())
