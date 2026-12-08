"""Offline eval against the hand-labelled truth. Exit code 1 if the gate fails."""
from __future__ import annotations

import sys

from device_gate import remediate
from device_gate.gate import GateError, Tenant, verify_chain
from device_gate.truth import DECOYS, REAL, SIGNINS


def _score(res: list[dict]) -> dict:
    rep = {(f["device"], f["check"]) for f in res if f["verdict"] == "verified"}
    real = {(d, c) for d, cs in REAL.items() for c in cs}
    tp = len(rep & real)
    return {"reported": len(rep), "tp": tp, "precision": round(tp / len(rep), 3) if rep else 0.0,
            "recall": round(tp / len(real), 3), "decoys_reported": len(rep & DECOYS)}


def evaluate() -> dict:
    t = Tenant()
    with_v = _score(t.run_scan(True))
    without_v = _score(Tenant().run_scan(False))
    sign_ok = sum(t.signin(u, a)["decision"] == want for u, a, want in SIGNINS)
    notes_ok = sum(remediate.validate_note(remediate.template_note(tk), tk) is None
                   for tk in t.tickets.values())
    self_blocked = False
    first = next(iter(t.tickets.values()))
    try:
        t.decide_ticket(first["id"], first["owner"], "approve", "CHG-1")
    except GateError:
        self_blocked = True
    t.decide_ticket(first["id"], "priya.nair", "approve", "CHG-1")
    gate = {
        "precision_1": with_v["precision"] == 1.0, "recall_1": with_v["recall"] == 1.0,
        "no_decoys": with_v["decoys_reported"] == 0, "signins": sign_ok == len(SIGNINS),
        "notes_valid": notes_ok == len(t.tickets), "self_approval_refused": self_blocked,
        "audit_chain": verify_chain(t.audit),
    }
    return {"with_verifier": with_v, "without_verifier": without_v,
            "signins": {"correct": sign_ok, "total": len(SIGNINS)},
            "tickets": {"opened": len(t.tickets), "notes_valid": notes_ok},
            "gate": gate, "pass": all(gate.values())}


def main() -> int:
    r = evaluate()
    for k in ("with_verifier", "without_verifier"):
        print(k, r[k])
    print("signins", r["signins"], "tickets", r["tickets"])
    for k, v in r["gate"].items():
        print(("PASS " if v else "FAIL ") + k)
    return 0 if r["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
