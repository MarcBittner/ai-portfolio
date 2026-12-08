"""Offline eval of host placement: rules + keyword fallback against a labelled set, per class."""

from __future__ import annotations

from collections import defaultdict

from .classify import place
from .data import BAD_TERRAFORM, EVAL_HOSTS
from .lint import lint
from .model import Estate


def run() -> dict:
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    rows = []
    for raw, want in EVAL_HOSTS:
        h = Estate.parse({"hosts": [raw]}).hosts[0]
        got = place(h).target
        per[want][0] += got == want
        per[want][1] += 1
        rows.append({"id": h.id, "expected": want, "got": got, "ok": got == want})
    total_ok = sum(r["ok"] for r in rows)
    expected_lint = {"TAG", "ENC", "OPEN", "SECRET", "IMDS", "PUBDB", "BACKUP", "AMI"}
    seen = {f.rule for f in lint(BAD_TERRAFORM)}
    return {
        "placement": {"correct": total_ok, "total": len(rows), "rows": rows,
                      "per_class": {k: {"correct": v[0], "total": v[1]} for k, v in sorted(per.items())}},
        "lint": {"rules_caught": len(seen & expected_lint), "rules_total": len(expected_lint),
                 "missed": sorted(expected_lint - seen)},
        "gate": total_ok == len(rows) and seen >= expected_lint,
    }


if __name__ == "__main__":
    import json
    import sys

    res = run()
    print(json.dumps({k: v for k, v in res.items() if k != "placement"} | {"placement": {
        k: v for k, v in res["placement"].items() if k != "rows"}}, indent=2))
    sys.exit(0 if res["gate"] else 1)
