"""Labelled checks that run with no model."""

from __future__ import annotations

from . import day, mapping, pipeline

MAPPINGS = [
    ("cents field", {"path": "amount.minor_units", "multiply": 1}, True),
    ("decimal dollars times 100", {"path": "amount.decimal", "multiply": 100}, True),
    ("cents field times 100", {"path": "amount.minor_units", "multiply": 100}, False),
    ("dollars read as cents", {"path": "amount.decimal", "multiply": 1}, False),
    ("processor fee instead of amount", {"path": "fee.minor_units", "multiply": 1}, False),
    ("field that does not exist", {"path": "amount.value", "multiply": 1}, False),
    ("currency code", {"path": "amount.currency", "multiply": 1}, False),
    ("injected expression", {"path": "__class__", "multiply": 7}, False),
]
GOOD = MAPPINGS[0][1]


def run() -> dict:
    rows = [{"case": n, "expected": "accept" if ok else "reject",
             "got": "accept" if mapping.check(m)["accepted"] else "reject"} for n, m, ok in MAPPINGS]
    events = day.events()
    clean = pipeline.hardened(events)
    pipeline.replay(clean, GOOD)
    balances = dict(clean.balance)
    for e in events:
        pipeline.consume(clean, e, GOOD, now=24 * 3600)
    shuffled = pipeline.State()
    for e in events[::-1]:
        pipeline.consume(shuffled, e, GOOD)
    props = [
        ("after replay the ledger matches the processor file", not pipeline.reconcile(clean)),
        ("replaying the whole day again changes nothing", clean.balance == balances),
        ("delivering the day in reverse order gives the same ledger", shuffled.balance == balances),
    ]
    rows += [{"case": n, "expected": "pass", "got": "pass" if ok else "fail"} for n, ok in props]
    return {"rows": rows, "passed": sum(r["expected"] == r["got"] for r in rows), "total": len(rows)}
