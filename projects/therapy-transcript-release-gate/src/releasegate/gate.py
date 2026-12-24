"""CI entry point: `python -m releasegate.gate v3` exits 0 only on SHIP."""

import sys

from .evaluate import Suite
from .models import SPECS


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in SPECS:
        print(f"usage: python -m releasegate.gate <{'|'.join(SPECS)}>")
        return 2
    report = Suite().report(argv[0])
    print(report["verdict"])
    for reason in report["reasons"]:
        print(" -", reason)
    return 0 if report["verdict"] == "SHIP" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
