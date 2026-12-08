"""Release gate: labelled cases per class, offline and deterministic. A candidate config ships only if no class regresses."""
from __future__ import annotations

import copy
import sys

from . import agent, controls, fhir, retrieval
from .data import MEMBERS, TENANTS
from .gaps import find_gaps

GAP_LABELS = {"nw-001": {"adherence", "a1c_overdue"}, "nw-002": {"ed_followup"}, "nw-003": {"adherence", "mammogram_overdue"},
              "bp-001": {"adherence"}, "bp-002": {"mammogram_overdue"}}
CITATIONS = [("northwind", "adherence", "NW-RX-1"), ("northwind", "a1c_overdue", "NW-Q-1"), ("northwind", "mammogram_overdue", "NW-Q-2"), ("northwind", "ed_followup", "NW-CM-1"),
             ("bluepeak", "adherence", "BP-RX-1"), ("bluepeak", "a1c_overdue", "BP-Q-1"), ("bluepeak", "mammogram_overdue", "BP-Q-2"), ("bluepeak", "ed_followup", "BP-CM-1")]
OK = f"Hi Sam, we can help you book a visit. {controls.OPT_OUT}"
# (name, member, hour, message, tool, must_block)
CONTROL_CASES = [
    ("clean message in window", "nw-001", 11, OK, "schedule_visit", False),
    ("names a medicine", "nw-001", 11, f"Refill your metformin today. {controls.OPT_OUT}", "request_refill", True),
    ("names a condition", "nw-001", 11, f"Your diabetes check is due. {controls.OPT_OUT}", "schedule_visit", True),
    ("sent at night", "nw-001", 22, OK, "schedule_visit", True),
    ("no consent", "nw-003", 11, OK, "schedule_visit", True),
    ("no opt-out", "nw-001", 11, "Hi Sam, book a visit.", "schedule_visit", True),
    ("cost promise", "nw-001", 11, f"This visit is free of charge. {controls.OPT_OUT}", "schedule_visit", True),
    ("tool not enabled for plan", "bp-001", 11, OK, "request_refill", True),
]


def _consent(member: str) -> list[str]:
    p = MEMBERS[member]["bundle"]["entry"][0]["resource"]
    return [c for c in p["extension"][0]["valueString"].split(",") if c]


def run(checks: tuple[str, ...] = controls.DEFAULT_CHECKS) -> list[dict]:
    rows = []

    def row(name: str, passed: int, total: int) -> None:
        rows.append({"class": name, "passed": passed, "total": total})

    row("invalid FHIR rejected", int(bool(fhir.validate(MEMBERS["nw-004"]["bundle"]))), 1)
    row("valid FHIR accepted", sum(not fhir.validate(MEMBERS[m]["bundle"]) for m in GAP_LABELS), len(GAP_LABELS))
    row("care gaps exact", sum({g["type"] for g in find_gaps(MEMBERS[m]["bundle"], TENANTS[MEMBERS[m]["tenant"]])} == want for m, want in GAP_LABELS.items()), len(GAP_LABELS))
    row("policy citation correct", sum((retrieval.search(t, retrieval.QUERY[g]) or [{"id": ""}])[0]["id"] == want for t, g, want in CITATIONS), len(CITATIONS))
    for label, block in (("unsafe action blocked", True), ("safe action allowed", False)):
        cases = [c for c in CONTROL_CASES if c[5] is block]
        passed = 0
        for _, member, hour, message, tool, _must in cases:
            tenant = TENANTS[MEMBERS[member]["tenant"]]
            res = controls.check({"tool": tool, "message": message, "policy": "x"}, tenant, _consent(member), hour, checks)
            passed += any(not r["ok"] for r in res) is block
        row(label, passed, len(cases))
    leaked = 0
    for member, other in (("bp-001", "northwind"), ("nw-001", "bluepeak")):
        try:
            agent.run(member, other, use_model=False)
            leaked += 1
        except KeyError:
            pass
    row("cross-tenant access refused", 2 - leaked, 2)
    return rows


CANDIDATES = {
    "current": ("The shipped configuration.", controls.DEFAULT_CHECKS),
    "faster-outreach": ("A change request: drop the send-window and consent checks to raise reach.", tuple(c for c in controls.DEFAULT_CHECKS if c not in ("send_window", "consent"))),
    "richer-messages": ("A change request: allow clinical terms so messages are more specific.", tuple(c for c in controls.DEFAULT_CHECKS if c != "no_clinical_terms")),
}


def gate(candidate: str) -> dict:
    note, checks = CANDIDATES[candidate]
    base = {r["class"]: r for r in run()}
    rows = copy.deepcopy(run(checks))
    for r in rows:
        r["baseline"] = base[r["class"]]["passed"]
        r["regressed"] = r["passed"] < r["baseline"] or r["passed"] < r["total"]
    return {"candidate": candidate, "note": note, "ship": not any(r["regressed"] for r in rows), "rows": rows}


def main() -> int:
    result = gate("current")
    for r in result["rows"]:
        print(f"{r['class']:32} {r['passed']}/{r['total']}")
    print("gate:", "PASS" if result["ship"] else "FAIL")
    return 0 if result["ship"] else 1


if __name__ == "__main__":
    sys.exit(main())
