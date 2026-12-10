"""CI step: `python -m rollgate plan.json`. Exit 0 auto-apply, 1 needs approval, 2 blocked or unreadable."""

import json
import sys

from .rules import BadPlan, review

try:
    with open(sys.argv[1]) as fh:
        r = review(json.load(fh))
except (IndexError, OSError, json.JSONDecodeError, BadPlan) as exc:
    print(f"cannot review: {exc}", file=sys.stderr)
    raise SystemExit(2) from exc
print(f"{r.verdict} (risk {r.score}/100), rollback: {r.as_dict()['strategy_name']}")
for f in r.findings:
    print(f"  {f.address} [{f.action}] {f.reason}")
raise SystemExit({"auto-apply": 0, "needs-approval": 1, "block": 2}[r.verdict])
