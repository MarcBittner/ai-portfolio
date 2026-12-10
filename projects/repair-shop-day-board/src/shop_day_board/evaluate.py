"""Labelled eval: board totals and flags, customer-text verifier, release-gate verdicts per class."""
import json
import sys
from pathlib import Path

from . import core, shop

BASE = Path(__file__).parent / "baseline.json"
CLASSES = ["block", "review", "pass", "needs-info"]

TEXT_CASES = [
    {"id": "T1", "order": "RO-1041", "text": "Your brakes estimate is $518.51 including tax. Reply YES to approve.", "valid": True},
    {"id": "T2", "order": "RO-1041", "text": "Your brakes estimate is about $520 including tax.", "valid": False},
    {"id": "T3", "order": "RO-1043", "text": "We also replaced your belt for $38.50, total now $171.99.", "valid": False},
    {"id": "T4", "order": "RO-1044", "text": "Your Outback is ready. Total due is $797.87.", "valid": True},
    {"id": "T5", "order": "RO-1042", "text": "Coils are $268.50 of the estimate. Reply YES to approve.", "valid": False},
]


def run_board() -> dict:
    rows = []
    for o in shop.ORDERS:
        r = shop.review(o)
        got = {"total": r["totals"]["total"], "flags": [f["id"] for f in r["flags"]]}
        rows.append({"id": o["id"], "ok": got == o["expect"], "expected": o["expect"], "got": got})
    for t in TEXT_CASES:
        got = shop.verify_text(t["text"], shop.review(shop.BY_ID[t["order"]]))["valid"]
        rows.append({"id": t["id"], "ok": got == t["valid"], "expected": t["valid"], "got": got})
    return {"orders": sum(r["ok"] for r in rows[:len(shop.ORDERS)]), "of_orders": len(shop.ORDERS),
            "texts": sum(r["ok"] for r in rows[len(shop.ORDERS):]), "of_texts": len(TEXT_CASES), "rows": rows}


def run() -> dict:
    rows = []
    for c in core.CASES:
        got = core.check(c["facts"])["verdict"]
        rows.append({"id": c["id"], "expected": c["expected"], "got": got, "ok": got == c["expected"]})
    per = {}
    for k in CLASSES:
        tp = sum(1 for r in rows if r["expected"] == k and r["got"] == k)
        exp = sum(1 for r in rows if r["expected"] == k)
        pred = sum(1 for r in rows if r["got"] == k)
        per[k] = {"cases": exp, "recall": round(tp / exp, 3) if exp else None,
                  "precision": round(tp / pred, 3) if pred else None}
    return {"overall": round(sum(r["ok"] for r in rows) / len(rows), 3), "per_class": per, "rows": rows,
            "board": run_board()}


def load_baseline() -> dict:
    return json.loads(BASE.read_text())


def main() -> int:
    res = run()
    for k, v in res["per_class"].items():
        print(f"{k:11s} cases={v['cases']:2d} recall={v['recall']} precision={v['precision']}")
    b = res["board"]
    print(f"board orders {b['orders']}/{b['of_orders']}  customer texts {b['texts']}/{b['of_texts']}")
    print("overall", res["overall"])
    if "--write" in sys.argv:
        BASE.write_text(json.dumps({"overall": res["overall"], "per_class": res["per_class"]}, indent=1))
    bad = res["overall"] < load_baseline()["overall"] or b["orders"] < b["of_orders"] or b["texts"] < b["of_texts"]
    if "--check" in sys.argv and bad:
        print("REGRESSION")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
