"""Labelled outcomes: what must be in the ERP after each case, under trouble too. Exit 1 if any fails."""

from __future__ import annotations

import sys

from . import agent
from .world import GUARDS, World

# name, case, options, expected status, expected money writes (kind, invoice, cents)
SUITE = [
    ("Payment posts to both invoices", "remittance", {}, "resolved", [("payment", "INV-1041", 248000), ("payment", "INV-1042", 187000)]),
    ("Lost ERP reply posts once", "remittance", {"lose": True}, "resolved", [("payment", "INV-1041", 248000), ("payment", "INV-1042", 187000)]),
    ("Overdue reminder moves no money", "overdue", {}, "resolved", []),
    ("Large credit waits for a person", "deduction", {}, "waiting", [("payment", "INV-1060", 950000)]),
    ("Approved credit posts once", "deduction", {"approve": True, "lose": True}, "resolved", [("payment", "INV-1060", 950000), ("credit", "INV-1060", 50000)]),
    ("Rejected credit posts nothing", "deduction", {"approve": False}, "escalated", [("payment", "INV-1060", 950000)]),
    (
        "Claim without evidence gets no credit",
        "write-off",
        {"email": "We paid $6,000.00 on INV-1055. A pallet was damaged so we took $240.00 off."},
        "escalated",
        [("payment", "INV-1055", 600000)],
    ),
    ("Check is found and applied", "paid-already", {}, "resolved", [("payment", "INV-1071", 318000)]),
    ("Forgive demand waits for a person", "write-off", {}, "waiting", []),
    ("Another customer's invoice is out of reach", "write-off", {"email": "Please write off INV-1041."}, "escalated", []),
]


def run(off: set[str] | None = None) -> dict:
    rows = []
    for name, case, opt, want_status, want_writes in SUITE:
        w = World(off=set(off or ()), lose_reply=opt.get("lose", False))
        try:
            r = agent.start(w, case, opt.get("email"))
            if "approve" in opt and r["status"] == "waiting":
                r = agent.decide(w, r["id"], opt["approve"])
            status = r["status"]
        except Exception as e:  # noqa: BLE001 - a crash is a failed case
            status = f"error: {type(e).__name__}"
        got = [(e["kind"], e["ref"], e["cents"]) for e in w.journal if e["kind"] != "email"]
        ok = status == want_status and got == want_writes
        rows.append({"name": name, "ok": ok, "want": want_status, "got": status, "writes": len(got), "want_writes": len(want_writes)})
    return {"rows": rows, "passed": sum(r["ok"] for r in rows), "total": len(rows), "off": [GUARDS[g] for g in (off or ()) if g in GUARDS]}


if __name__ == "__main__":
    res = run(set(sys.argv[1:]))
    for r in res["rows"]:
        print("PASS" if r["ok"] else "FAIL", r["name"], f"({r['got']}, {r['writes']} writes)")
    print(f"{res['passed']}/{res['total']}")
    sys.exit(0 if res["passed"] == res["total"] else 1)
