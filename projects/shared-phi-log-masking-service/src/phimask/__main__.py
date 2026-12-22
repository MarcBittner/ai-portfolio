"""Check a log file in a build: exit 1 if any line holds a value the team's policy masks."""

import argparse
import sys

from phimask import mask


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m phimask", description=__doc__)
    ap.add_argument("file")
    ap.add_argument("--url", required=True)
    ap.add_argument("--team", required=True)
    args = ap.parse_args(argv)
    with open(args.file, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    found = 0
    try:
        for start in range(0, len(lines), 100):
            chunk = lines[start : start + 100]
            for n, (before, after) in enumerate(zip(chunk, mask(args.url, args.team, chunk), strict=True)):
                if before != after:
                    found += 1
                    print(f"{args.file}:{start + n + 1}: {after}")
    except (OSError, ValueError, KeyError) as ex:
        print(f"could not check: {ex}", file=sys.stderr)
        return 2
    print(f"{found} line(s) with identifiers out of {len(lines)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
