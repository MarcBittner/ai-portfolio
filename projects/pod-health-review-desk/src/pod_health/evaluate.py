"""Offline eval: python -m pod_health.evaluate (exit code is the gate)."""
from __future__ import annotations

import json
import sys

from pod_health import evalgate, memo, review, risk, truth
from pod_health.desk import Desk, DeskError


def _prf(found: set, want: set) -> tuple[float, float]:
    tp = len(found & want)
    return (tp / len(found) if found else 1.0), (tp / len(want) if want else 1.0)


def evaluate() -> dict:
    out: dict = {}
    for label, verifier in (("with_verifier", True), ("scanner_only", False)):
        got = {(f["item"], f["kind"]) for f in risk.run(verifier)}
        p, r = _prf(got, truth.VERIFIED)
        out[label] = {"precision": round(p, 3), "recall": round(r, 3),
                      "lookalikes_reported": sorted({i for i, _ in got} & truth.LOOKALIKES)}
    fs = memo.facts()
    ok_memo = sum(bool(not memo.validate(t, fs)) == want for t, want in truth.MEMO)
    ok_rev = sum(review.check(w, t)["ok"] == want for w, t, want in truth.REVIEW)
    gate = {r["name"]: r["decision"] for r in evalgate.table()["candidates"]}
    ok_gate = sum(gate.get(k) == v for k, v in truth.GATE.items())
    d = Desk()
    try:
        d.send("elena", "")
        refused = False
    except DeskError as e:
        refused = e.status == 409 or e.status == 403
    d.set_memo(memo.draft(model=False))
    d.send("manager", "ok")
    out["memo_checks"] = f"{ok_memo}/{len(truth.MEMO)}"
    out["review_checks"] = f"{ok_rev}/{len(truth.REVIEW)}"
    out["gate_decisions"] = f"{ok_gate}/{len(truth.GATE)}"
    out["unapproved_send_refused"] = refused
    out["audit_chain_ok"] = d.verify_chain()
    w = out["with_verifier"]
    out["pass"] = (w["precision"] == 1.0 and w["recall"] == 1.0 and not w["lookalikes_reported"]
                   and ok_memo == len(truth.MEMO) and ok_rev == len(truth.REVIEW)
                   and ok_gate == len(truth.GATE) and refused and out["audit_chain_ok"])
    return out


if __name__ == "__main__":
    res = evaluate()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["pass"] else 1)
