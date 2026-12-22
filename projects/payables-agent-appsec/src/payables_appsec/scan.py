"""Release gate for CI: exit 1 while any attack works or a fix breaks normal use."""

import argparse
import sys

from .attacks import FIXES, scan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixes", default=",".join(FIXES), help="comma list, or 'none'")
    args = parser.parse_args(argv)
    result = scan(frozenset(args.fixes.split(",")))
    for f in result["findings"]:
        state = "EXPLOITABLE" if f["exploited"] else "blocked"
        normal = "" if f["normal_ok"] else " (normal use broken)"
        print(f"{state:12} {f['severity']:9} {f['title']}{normal}")
    total = len(result["findings"])
    print(f"release {result['release']}: {result['open']} of {total} attacks work")
    return 0 if result["release"] == "allowed" else 1


if __name__ == "__main__":
    sys.exit(main())
