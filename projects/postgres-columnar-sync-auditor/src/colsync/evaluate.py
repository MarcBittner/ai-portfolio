"""Gate: every defect is detected and repaired, the correct loader stays clean."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from . import diagnose as dx
from .pg import Cluster
from .pipeline import SCENARIOS, Run


def evaluate(cluster: Cluster, root: Path) -> dict:
    rows = []
    for n, name in enumerate(SCENARIOS):
        run = Run(cluster, root, name, 9000 + n)
        run.execute()
        report = run.report
        row = {"scenario": name,
               "count_check": not report["counts_match"],
               "schema_check": bool(report["missing_columns"]),
               "value_check": any(c["differing"] and c["column"] not in report["missing_columns"]
                                  for c in report["columns"]),
               "diagnosed": dx.verdict(report)}
        row["clean_after_repair"] = report["clean"] if report["clean"] else \
            run.repair()["report"]["clean"]
        row["pass"] = row["diagnosed"] == name and row["clean_after_repair"]
        rows.append(row)
    return {"rows": rows, "passed": all(r["pass"] for r in rows),
            "missed_by_counts": sum(not r["count_check"] for r in rows
                                    if r["scenario"] != "healthy"),
            "defects": len(rows) - 1}


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="cs") as tmp:
        cluster = Cluster(Path(tmp))
        cluster.start()
        try:
            result = evaluate(cluster, Path(tmp) / "wh")
        finally:
            cluster.stop()
    for row in result["rows"]:
        print("  ".join(f"{k}={v}" for k, v in row.items()))
    print("GATE", "PASS" if result["passed"] else "FAIL")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
