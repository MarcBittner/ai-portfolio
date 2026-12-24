"""The same gate for a pipeline: exit code 0 ships, 1 waits, 2 blocks, 3 is bad input."""

import argparse
import sys
from pathlib import Path

from . import forecast
from .jobspec import InputError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="longrun", description=__doc__)
    parser.add_argument("running", type=Path, help="jobspec that is live now")
    parser.add_argument("merged", type=Path, help="jobspec from the merge")
    parser.add_argument("cluster", type=Path, help="cluster file with nodes and runs")
    asked = parser.parse_args(argv)
    try:
        result = forecast.check(*(path.read_text() for path in (asked.running, asked.merged, asked.cluster)))
    except (InputError, OSError, UnicodeDecodeError) as error:
        print(error, file=sys.stderr)
        return 3
    print(result["verdict"]["title"])
    for line in result["verdict"]["reasons"] + result["notes"]:
        print("-", line)
    for way in result["ways"]:
        if way["id"] == result["recommended"] != "now":
            print(f"Instead: {way['title']}, from {way['starts_at'][:16].replace('T', ' ')}")
    return {"go": 0, "hold": 1, "stop": 2}[result["verdict"]["level"]]


if __name__ == "__main__":
    sys.exit(main())
