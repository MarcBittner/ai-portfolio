"""Runs the rules over the 40 labelled half hours and counts what they got right."""
from . import records, rules


def run(progress: dict) -> None:
    for case in records.SCORED:
        result = rules.analyse(records.build(case))
        progress["cases"].append({
            "what": case["what"], "expected": case["incident"], "said": result["incident"],
            "origin_ok": result["origin"] == case["origin"] if case["incident"] else None,
        })


def count(cases: list) -> dict:
    incidents = [c for c in cases if c["expected"]]
    return {
        "done": len(cases), "total": len(records.SCORED),
        "right": sum(c["said"] == c["expected"] for c in cases),
        "missed": sum(c["expected"] and not c["said"] for c in cases),
        "woken": sum(c["said"] and not c["expected"] for c in cases),
        "incidents": len(incidents),
        "origin_right": sum(bool(c["origin_ok"]) for c in incidents),
    }
