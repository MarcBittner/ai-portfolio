"""nodeplan <cluster.yaml>: print findings and the patch. Exit 1 when there are findings, so CI can gate on it."""

from __future__ import annotations

import sys
from pathlib import Path

from nodeplan.plan import patch, review
from nodeplan.sim import parse


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: nodeplan <cluster.yaml>", file=sys.stderr)
        return 2
    try:
        rev = review(parse(Path(args[0]).read_text()))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    b, a = rev["before"], rev["after"]
    print(f"{rev['title']}: {len(rev['findings'])} finding(s)")
    for f in rev["findings"]:
        print(f"  [{f['severity']}] {f['title']}: {f['evidence']} -> {f['fix']}")
    print(f"pending pod-minutes/day {b['pending_pod_minutes']} -> {a['pending_pod_minutes']}; cost/day ${b['cost_usd_day']} -> ${a['cost_usd_day']}")
    if rev["changes"]:
        print(patch(rev), end="")
    return 1 if rev["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
