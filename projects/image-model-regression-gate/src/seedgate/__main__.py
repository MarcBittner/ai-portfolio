"""python -m seedgate results.csv: the gate as a CI step. Exit 0 merge, 1 block, 2 not decided, 3 bad input."""

import argparse
import math
import os
import sys

from .results import BadResults, explain, judge_all, next_matrix, parse
from .rules import overall


class Parser(argparse.ArgumentParser):
    def error(self, message):
        """argparse exits with 2, which here means "not decided"."""
        self.print_usage(sys.stderr)
        self.exit(3, f"seedgate: {message}\n")


def main(argv=None):
    ap = Parser(prog="seedgate", description="Judge old against new, seed by seed.")
    ap.add_argument("results", help="CSV with the columns pair, seed, old, new; scores from 0 to 100")
    ap.add_argument("--allowed-loss", type=float, default=3.0)
    args = ap.parse_args(argv)
    if not (math.isfinite(args.allowed_loss) and args.allowed_loss >= 0):
        ap.error("--allowed-loss must be 0 or more")
    try:
        with open(args.results, encoding="utf-8") as f:
            pairs = parse(f.read())
        verdicts = judge_all(pairs, args.allowed_loss)
    except (BadResults, OSError, UnicodeDecodeError) as err:
        print(f"seedgate: {err}", file=sys.stderr)
        return 3
    words = {"pass": "PASS ", "block": "BLOCK", "more": "MORE "}
    for pair, v in verdicts.items():
        word = "CLOSE" if v.reason == "limit" else words[v.state]
        print(f"{word} {pair}: {explain(v, args.allowed_loss, rerun=False)} ({v.n} seeds)")
    state = overall(v.state for v in verdicts.values())
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"verdict={state}\nmatrix={next_matrix(verdicts, pairs)}\n")
    print({"pass": "merge", "block": "do not merge", "more": "not decided yet"}[state])
    return {"pass": 0, "block": 1, "more": 2}[state]


if __name__ == "__main__":
    sys.exit(main())
