"""python -m taskbench audit [task ...]: exit 1 if a task is not ready under the hardened verifier."""

import sys

from taskbench import engine
from taskbench.catalog import TASKS


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "audit":
        print(__doc__)
        return 2
    failed = 0
    for key in argv[1:] or TASKS:
        report = engine.audit(key, "hardened", pinned=True)
        failed += not report["ready"]
        print(f"{key}: {'ready' if report['ready'] else 'NOT READY'}")
        for row in report["rows"]:
            mark = "accept" if row["passed"] else "reject"
            print(f"  {mark}  {row['label']}  {row['detail']}")
    return 1 if failed else 0


raise SystemExit(main(sys.argv[1:]))
