"""Scored against generator ground truth over 4 seeds x 2 variants (second variant: one child alarm arrives late)."""

from __future__ import annotations

import json
from typing import Any

from .correlate import attribution, correlate
from .data import build_feed
from .ingest import ingest

MIN_REDUCTION = 0.70


def _case(seed: int, late: bool) -> dict[str, Any]:
    alarms, truth = build_feed(seed, late_child=late)
    msgs = [json.dumps(a) for a in alarms]
    res = correlate(ingest(msgs)["alarms"])
    pred = attribution(res)
    wrong = sorted(i for i in truth if pred.get(i) != truth[i])
    truth_roots = {v for v in truth.values() if v != "SUPPRESSED"}
    pred_roots = {i["key"] for i in res["incidents"]}
    merged = sum(
        1
        for inc in res["incidents"]
        if len({truth[i] for i in inc["alarm_ids"]} - {"SUPPRESSED"}) > 1
    )
    crit_missed = [r for r in truth_roots if r.endswith("door_forced") and r not in pred_roots]
    return {
        "seed": seed, "late_child": late, "alarms": len(alarms), "tickets": len(res["incidents"]),
        "expected_tickets": len(truth_roots), "exact": pred_roots == truth_roots and not wrong,
        "wrong_alarms": wrong, "wrong_merges": merged, "critical_missed": crit_missed,
        "correct": len(truth) - len(wrong),
    }  # fmt: skip


def run() -> dict[str, Any]:
    cases = [_case(s, late) for s in range(4) for late in (False, True)]
    total = sum(c["alarms"] for c in cases)
    correct = sum(c["correct"] for c in cases)
    tickets = sum(c["tickets"] for c in cases)
    clean = [c for c in cases if not c["late_child"]]
    late = [c for c in cases if c["late_child"]]
    summary = {
        "cases": len(cases),
        "alarms": total,
        "tickets": tickets,
        "ticket_reduction": round(1 - tickets / total, 3),
        "attribution_accuracy": round(correct / total, 4),
        "exact_ticket_sets_clean": f"{sum(c['exact'] for c in clean)}/{len(clean)}",
        "exact_ticket_sets_late_child": f"{sum(c['exact'] for c in late)}/{len(late)}",
        "wrong_merges": sum(c["wrong_merges"] for c in cases),
        "critical_missed": sum(len(c["critical_missed"]) for c in cases),
    }
    gate = {
        "critical_missed == 0": summary["critical_missed"] == 0,
        "wrong_merges == 0": summary["wrong_merges"] == 0,
        f"ticket_reduction >= {MIN_REDUCTION}": summary["ticket_reduction"] >= MIN_REDUCTION,
        "clean variants all exact": summary["exact_ticket_sets_clean"].split("/")[0]
        == summary["exact_ticket_sets_clean"].split("/")[1],
    }
    failures = [
        {"seed": c["seed"], "late_child": c["late_child"], "wrong_alarms": c["wrong_alarms"],
         "note": "child alarm arrived after the 600 s causal window, so it opened its own ticket"}
        for c in cases if not c["exact"]
    ]  # fmt: skip
    return {"summary": summary, "gate": gate, "passed": all(gate.values()), "failures": failures,
            "baseline": "one ticket per distinct alarm", "cases": cases}  # fmt: skip


if __name__ == "__main__":
    r = run()
    print(json.dumps(r["summary"], indent=2))
    print("gate:", r["gate"], "PASS" if r["passed"] else "FAIL")
    for f in r["failures"]:
        print("miss:", f["seed"], f["late_child"], f["wrong_alarms"])
