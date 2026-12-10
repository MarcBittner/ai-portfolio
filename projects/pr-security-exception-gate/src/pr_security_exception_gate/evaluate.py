"""Labelled-case eval: per-class precision/recall of the gate verdict and a regression gate."""
import json
import sys
from datetime import date
from pathlib import Path

from . import core

BASE = Path(__file__).parent / "baseline.json"
CLASSES = ["pass", "pass-with-exceptions", "fail"]
FIXED_DAY = date(2026, 12, 10)


def run(today: date = FIXED_DAY) -> dict:
    rows = []
    for c in core.DATA["cases"]:
        got = core.gate(c["pr"], c["exceptions"], today)["verdict"]
        rows.append({"id": c["id"], "pr": c["pr"], "expected": c["expected"], "got": got, "ok": got == c["expected"]})
    per = {}
    for k in CLASSES:
        tp = sum(1 for r in rows if r["expected"] == k and r["got"] == k)
        exp = sum(1 for r in rows if r["expected"] == k)
        pred = sum(1 for r in rows if r["got"] == k)
        per[k] = {"cases": exp, "recall": round(tp / exp, 3) if exp else None,
                  "precision": round(tp / pred, 3) if pred else None}
    return {"overall": round(sum(r["ok"] for r in rows) / len(rows), 3), "per_class": per, "rows": rows}


def load_baseline() -> dict:
    return json.loads(BASE.read_text())


def main() -> int:
    res = run()
    for k, v in res["per_class"].items():
        print(f"{k:21s} cases={v['cases']:2d} recall={v['recall']} precision={v['precision']}")
    print("overall", res["overall"])
    if "--write" in sys.argv:
        BASE.write_text(json.dumps({"overall": res["overall"], "per_class": res["per_class"]}, indent=1))
    if "--check" in sys.argv and res["overall"] < load_baseline()["overall"]:
        print("REGRESSION")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
