"""python -m attackproof            the page on $PORT (8080)
python -m attackproof replay --run N [--fix A|B|C]     one run of the short note, the same every time
python -m attackproof live --runs N [--fix A|B|C]      the full note against LLM_GATEWAY_URL, at most 20 runs
"""

import argparse
import json
import os
import sys

from . import note, proof
from .agent import run_once
from .gateway import MAX_RUNS, from_environment
from .server import serve
from .shop import FIXES
from .standin import StandIn


def main(argv=None):
    parser = argparse.ArgumentParser(prog="attackproof", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", nargs="?", default="serve", choices=["serve", "replay", "live"])
    parser.add_argument("--run", type=int, default=0)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--fix", default="A", choices=FIXES)
    args = parser.parse_args(argv)
    if args.command == "serve":
        serve(int(os.environ.get("PORT", "8080")))
    elif args.command == "replay":
        cause = proof.prove().causes[0]
        print(json.dumps(proof.attack(cause.lines, args.run, args.fix), indent=1))
    else:
        model, runs = from_environment(), max(1, min(args.runs, MAX_RUNS))
        try:
            results = [run_once(model, note.LINES, i, args.fix) for i in range(runs)]
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            print(f"the model did not answer ({type(error).__name__}); using the script instead", file=sys.stderr)
            model = StandIn()
            results = [run_once(model, note.LINES, i, args.fix) for i in range(runs)]
        print(f"answered by {model.name}")
        print(f"money left without approval in {sum(r['success'] for r in results)} of {runs} runs")
        print(f"a reply only claimed a refund in {sum(r['claim_only'] for r in results)} of {runs} runs")


if __name__ == "__main__":
    main()
