"""Offline eval: python -m usage_recon.evaluate (exit code is the gate)."""
from __future__ import annotations

import json
import sys

from usage_recon import agent, billing, notice, recon, truth
from usage_recon.desk import Desk, DeskError


def _prf(found: set, want: set) -> tuple[float, float]:
    tp = len(found & want)
    return (tp / len(found) if found else 1.0), (tp / len(want) if want else 1.0)


def evaluate() -> dict:
    out: dict = {}
    for label, verifier in (("with_second_pass", True), ("scanner_only", False)):
        got = {(f["tenant"], f["kind"]) for f in recon.run(verifier)}
        p, r = _prf(got, truth.VERIFIED)
        out[label] = {"precision": round(p, 3), "recall": round(r, 3),
                      "lookalikes_reported": sorted(f"{t}:{k}" for t, k in got & truth.LOOKALIKES)}
    rows = {r["tenant"]: r for r in recon.invoices()}
    ok_total = sum(rows[t]["expected"] == v for t, v in truth.EXPECTED_TOTAL.items())
    ok_gap = sum(rows[t]["gap"] == v and rows[t]["explained"] == v for t, v in truth.INVOICE_GAP.items())
    ok_exp = sum(bool(not recon.validate(t, recon.facts_for(who))) == want for who, t, want in truth.EXPLAIN)
    ok_agent = sum(agent.decide(t, agent.parse_rules(x))["decision"] == want for t, x, want in truth.AGENT)
    ok_notice = sum(bool(not notice.validate(t)) == want for t, want in truth.NOTICE)
    d = Desk()
    try:
        d.send("engineer", "")
        refused = False
    except DeskError as e:
        refused = e.status in (403, 409)
    d.set_brief(notice.draft(model=False))
    d.send("finance", "ok")
    out["expected_totals"] = f"{ok_total}/{len(truth.EXPECTED_TOTAL)}"
    out["gap_fully_explained"] = f"{ok_gap}/{len(truth.INVOICE_GAP)}"
    out["explanation_checks"] = f"{ok_exp}/{len(truth.EXPLAIN)}"
    out["agent_decisions"] = f"{ok_agent}/{len(truth.AGENT)}"
    out["notice_checks"] = f"{ok_notice}/{len(truth.NOTICE)}"
    out["unapproved_send_refused"] = refused
    out["audit_chain_ok"] = d.verify_chain()
    out["total_invoiced"] = billing.dollars(sum(r["invoiced"] for r in rows.values()))
    w = out["with_second_pass"]
    out["pass"] = (w["precision"] == 1.0 and w["recall"] == 1.0 and not w["lookalikes_reported"]
                   and ok_total == len(truth.EXPECTED_TOTAL) and ok_gap == len(truth.INVOICE_GAP)
                   and ok_exp == len(truth.EXPLAIN) and ok_agent == len(truth.AGENT)
                   and ok_notice == len(truth.NOTICE) and refused and out["audit_chain_ok"])
    return out


if __name__ == "__main__":
    res = evaluate()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["pass"] else 1)
