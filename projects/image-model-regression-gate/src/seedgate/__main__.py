"""python -m seedgate results.csv: the gate as a CI step. Exit 0 merge, 1 block, 2 needs more seeds, 3 bad input."""

import argparse
import os
import sys

from .results import BadResults, explain, judge_all, next_matrix, parse
from .rules import overall


def main(argv=None):
    ap = argparse.ArgumentParser(prog="seedgate", description="Judge old against new, seed by seed.")
    ap.add_argument("results", help="CSV with the columns pair, seed, old, new")
    ap.add_argument("--allowed-loss", type=float, default=3.0)
    args = ap.parse_args(argv)
    try:
        with open(args.results, encoding="utf-8") as f:
            verdicts = judge_all(parse(f.read()), args.allowed_loss)
    except (BadResults, OSError, UnicodeDecodeError) as err:
        print(f"seedgate: {err}", file=sys.stderr)
        return 3
    words = {"pass": "PASS ", "block": "BLOCK", "more": "MORE "}
    for pair, v in verdicts.items():
        print(f"{words[v.state]} {pair}: {explain(v, args.allowed_loss)} ({v.n} seeds)")
    state = overall(v.state for v in verdicts.values())
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"verdict={state}\nmatrix={next_matrix(verdicts)}\n")
    print({"pass": "merge", "block": "do not merge", "more": "not decided yet"}[state])
    return {"pass": 0, "block": 1, "more": 2}[state]


if __name__ == "__main__":
    sys.exit(main())
