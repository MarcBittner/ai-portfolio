"""CI step: `python -m cfnimport template.yaml running.json [--adopt]`. Exit 0 zero changes, 1 changes or unverified, 2 would destroy or unreadable."""

import json
import sys

from .plan import build
from .template import BadInput, load

args = [a for a in sys.argv[1:] if a != "--adopt"]
try:
    with open(args[0]) as fh:
        doc = load(fh.read())
    live = {}
    if len(args) > 1:
        with open(args[1]) as fh:
            live = json.load(fh)
    p = build(doc, live, "--adopt" in sys.argv)
except (IndexError, OSError, json.JSONDecodeError, BadInput) as exc:
    print(f"cannot plan: {exc}", file=sys.stderr)
    raise SystemExit(2) from exc
print(p["hcl"])
print(f"{p['summary']} {p['headline']}", file=sys.stderr)
for r in p["resources"]:
    for d in r["diffs"]:
        print(f"  {r['address']} {d['attr']}: code {d['code']!r}, running {d['live']!r}{' (forces replacement)' if d['replaces'] else ''}", file=sys.stderr)
raise SystemExit({"ready": 0, "changes": 1, "unverified": 1, "blocked": 2}[p["state"]])
