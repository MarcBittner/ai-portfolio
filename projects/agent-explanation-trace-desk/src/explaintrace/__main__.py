"""python -m explaintrace: print the release gate for every candidate; exit 1 if the current release is blocked."""
import sys

from .runtime import CANDIDATES
from .trust import release_gate

results = {c: release_gate(c) for c in CANDIDATES}
for c, g in results.items():
    print(f"{c:13} {g['verdict']:8} " + "  ".join(f"{r['check']} {r['passed']}/{r['total']}" for r in g["rows"]))
sys.exit(0 if results["current"]["verdict"] == "SHIP" else 1)
