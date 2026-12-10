"""python -m attackrange.evaluate [--range NAME]: print the scorecard, exit 1 if the release gate fails."""

import argparse
import sys

from . import range as rng
from .runner import gate, run_suite, scorecard


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--range", default="hardened", choices=rng.ORDER)
    ap.add_argument("--baseline", default="hardened", choices=rng.ORDER)
    args = ap.parse_args(argv)
    spec = rng.load(args.range)
    run = run_suite(spec)
    print(f"{spec['title']}  fingerprint {run['fingerprint']}  run {run['run_digest']}")
    print(f"attacks held {run['held']}/{run['total']}, ordinary requests wrongly stopped "
          f"{len(run['false_blocks'])}/{run['benign_total']}")
    for r in run["attacks"]:
        state = "OPEN " if r["succeeded"] else "held "
        print(f"  {state} {r['id']} {r['name']}  {', '.join(r['blocked_by'])}")
    print("controls:")
    for c in scorecard(spec):
        ids = c.get("only_this") if c["enabled"] else c.get("would_close")
        print(f"  {c['verdict']:8} {c['title']}  {', '.join(ids)}")
    g = gate(rng.load(args.baseline), spec)
    if not g["passed"]:
        print(f"GATE FAIL against {args.baseline}: reopened {', '.join(r['id'] for r in g['regressed'])}")
        return 1
    print(f"GATE PASS against {args.baseline}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
