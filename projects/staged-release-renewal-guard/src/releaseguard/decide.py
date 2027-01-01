"""For a release pipeline. Exit code: 0 give it to everyone, 1 stop, 2 wait, 64 wrong use, 66 no figures."""

import argparse
import os
import sqlite3
import sys

from .report import report
from .world import HORIZON

CODES = {"go": 0, "stop": 1, "wait": 2}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="releaseguard.decide", description=__doc__)
    parser.add_argument("--release", required=True, choices=("android", "ios", "web"))
    parser.add_argument("--day", type=int, default=8, choices=range(1, HORIZON + 1))
    parser.add_argument("--share", type=int, default=10, choices=(1, 5, 10, 50))
    parser.add_argument("--margin", type=int, default=3, choices=(1, 2, 3, 5, 10))
    parser.add_argument("--db", default=os.environ.get("FIGURES_DB", "figures.db"))
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        # argparse would exit 2, which here means "wait".
        return 0 if stop.code == 0 else 64
    try:
        conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
        result = report(conn, args.release, args.day, args.share, args.margin)
    except (sqlite3.Error, LookupError) as error:
        print(f"no figures: {error}", file=sys.stderr)
        return 66
    print(result["headline"])
    print(result["reason"])
    print(result["next_step"])
    return CODES[result["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
