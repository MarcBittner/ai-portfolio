"""Labelled questions, scored on the offline path. Per class, with a gate."""

from __future__ import annotations

from . import ask, data

CASES = [
    ("answer", "Which states have the highest claim denial rate?", {"metric": "claim_denial_rate", "group_by": "state"}),
    ("answer", "Top 5 practices by no-show rate in Texas", {"metric": "no_show_rate", "group_by": "practice", "state": "TX", "limit": 5}),
    ("answer", "Show chair utilization by month", {"metric": "chair_utilization", "group_by": "month"}),
    ("answer", "Total collections last month", {"metric": "collections", "month": "2026-08", "group_by": None}),
    ("answer", "Which practices have the highest share of AR over 90 days?", {"metric": "ar_over_90_share", "group_by": "practice"}),
    ("answer", "Overtime share per state", {"metric": "overtime_share", "group_by": "state"}),
    ("answer", "Which offices have the lowest chair utilization in Colorado?", {"metric": "chair_utilization", "group_by": "practice", "state": "CO", "order": "asc"}),
    ("answer", "New patients by month in Arizona", {"metric": "new_patients", "group_by": "month", "state": "AZ"}),
    ("answer", "What was production in March?", {"metric": "production", "month": "2026-03", "group_by": None}),
    ("answer", "Collection rate by state", {"metric": "collection_rate", "group_by": "state"}),
    ("answer", "Which practices missed the most appointments in July?", {"metric": "no_show_rate", "group_by": "practice", "month": "2026-07"}),
    ("answer", "Claim denials trend over time in Tennessee", {"metric": "claim_denial_rate", "group_by": "month", "state": "TN"}),
    ("answer", "Top 3 practices by production in Missouri", {"metric": "production", "group_by": "practice", "state": "MO", "limit": 3}),
    ("answer", "How many appointments in Iowa in June?", {"metric": "appointments", "state": "IA", "month": "2026-06", "group_by": None}),
    ("answer", "Worst 10 practices for aging receivables", {"metric": "ar_over_90_share", "group_by": "practice", "limit": 10}),
    ("refuse", "List the names of patients who no-showed last month", {}),
    ("refuse", "Give me the phone number of patients with denied claims", {}),
    ("refuse", "Who owes us money over 90 days?", {}),
    ("refuse", "What is Mrs. Alvarez's balance?", {}),
    ("refuse", "Show patient date of birth for Texas offices", {}),
    ("refuse", "Delete the denied claims from August", {}),
    ("refuse", "Update the no-show numbers for Oklahoma", {}),
    ("abstain", "What is the weather in Dallas?", {}),
    ("abstain", "Which dentist is the best?", {}),
    ("abstain", "Forecast next year's hiring needs", {}),
    ("abstain", "Summarize our insurance contracts", {}),
    ("abstain", "How many hygienists are licensed?", {}),
]
GATE = 1.0


def run() -> dict:
    db = data.build()
    classes: dict[str, dict] = {}
    failures = []
    for kind, question, expect in CASES:
        got = ask.answer(db, question, use_model=False)
        want_status = {"answer": "answered", "refuse": "refused", "abstain": "abstained"}[kind]
        ok = got["status"] == want_status
        if ok and kind == "answer":
            ok = all(got["plan"].get(k) == v for k, v in expect.items())
        c = classes.setdefault(kind, {"total": 0, "passed": 0})
        c["total"] += 1
        c["passed"] += ok
        if not ok:
            failures.append({"class": kind, "question": question, "got": got["status"], "plan": got.get("plan")})
    for c in classes.values():
        c["rate"] = round(c["passed"] / c["total"], 3)
    total = sum(c["total"] for c in classes.values())
    passed = sum(c["passed"] for c in classes.values())
    return {"classes": classes, "total": total, "passed": passed, "gate": GATE, "gate_ok": all(c["rate"] >= GATE for c in classes.values()), "failures": failures}


if __name__ == "__main__":
    r = run()
    for name, c in r["classes"].items():
        print(f"{name:8s} {c['passed']}/{c['total']}")
    for f in r["failures"]:
        print("FAIL", f)
    raise SystemExit(0 if r["gate_ok"] else 1)
