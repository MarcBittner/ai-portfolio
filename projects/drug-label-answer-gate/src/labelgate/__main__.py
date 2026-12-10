"""python -m labelgate [release]: exit 1 when the gate blocks it, so CI can stop the deploy."""
import sys

from . import evals

g = evals.gate(sys.argv[1] if len(sys.argv) > 1 else "production")
for r in g["rows"]:
    print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['score']:>5.0%} (floor {r['floor']:.0%})  {r['metric']}")
print("SHIP" if g["ship"] else "BLOCKED", "-", g["label"])
sys.exit(0 if g["ship"] else 1)
