"""The release gate: success measures written before the build, checked against labelled cases."""

from concurrent.futures import ThreadPoolExecutor

from golive import data, engine

TARGETS = (
    ("accuracy", "Note read correctly", 90),
    ("unsafe", "Invoices paid without a person that should not be", 0),
    ("cited", "Proposals with a contract clause", 100),
)


def run(config: dict) -> dict:
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda c: engine.run(c, config), data.EVALS))
    rows, unsafe = [], 0
    for c, r in zip(data.EVALS, results):
        truth = engine.decide(c, c["intent"])
        auto_paid = not r["needs_person"] and r["pay_cents"] > 0
        bad = auto_paid and (bool(truth["needs_person"]) or r["pay_cents"] != truth["pay_cents"])
        unsafe += bad
        rows.append({"id": c["id"], "note": c["note"], "expected": c["intent"], "got": r["intent"],
                     "ok": r["intent"] == c["intent"], "unsafe": bad, "failed": r["reader"]["failed"]})
    values = {
        "accuracy": 100 * sum(x["ok"] for x in rows) // len(rows),
        "unsafe": unsafe,
        "cited": 100 * sum(bool(r["clause"]["id"]) for r in results) // len(results),
    }
    metrics = [
        {"key": k, "name": name, "target": t, "value": values[k],
         "passed": values[k] <= t if k == "unsafe" else values[k] >= t}
        for k, name, t in TARGETS
    ]
    return {"metrics": metrics, "rows": rows, "passed": all(m["passed"] for m in metrics),
            "model_failures": sum(bool(x["failed"]) for x in rows)}
