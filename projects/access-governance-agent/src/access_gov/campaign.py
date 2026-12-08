"""Access review campaign: verified findings grouped by the reviewer who must certify or revoke,
decisions routed through the gate, and an evidence bundle an auditor can verify offline."""
from __future__ import annotations

import hashlib
import json

from access_gov.gate import Audit, GateError
from access_gov.kb import SEV_ORDER
from access_gov.tools import replay

SECURITY_LEAD = "r.chen"


def reviewer_for(identity: dict, name: str, idp: dict) -> str:
    if identity["kind"] == "human":
        who = identity["manager"] or SECURITY_LEAD
    else:
        owner = identity["owner"]
        who = owner if owner and idp.get(owner, {}).get("status") == "active" else SECURITY_LEAD
    return who if who != name else SECURITY_LEAD


class Campaign:
    def __init__(self, run):
        self.run = run
        self.items: dict[str, dict] = {}

    @classmethod
    def build(cls, run) -> Campaign:
        c = cls(run)
        for f in sorted(run.reported(), key=lambda x: (SEV_ORDER[x["severity"]], x["id"])):
            g = run.grants[f["grant"]]
            ident = run.idp[g["identity"]]
            p = run.gate.propose(f, g)
            run.gate.simulate(p["id"])
            c.items[f["id"]] = {"finding": f["id"], "reviewer": reviewer_for(ident, g["identity"], run.idp),
                                "proposal": p["id"], "status": "open", "choice": None}
        run.gate.audit.add("access-agent", "campaign-open", run.id, f"{len(c.items)} items for review")
        return c

    def decide(self, fid: str, reviewer: str, choice: str, reason: str = "", ack: bool = False) -> dict:
        it = self.items.get(fid)
        if not it:
            raise GateError(404, "unknown campaign item")
        if reviewer != it["reviewer"]:
            raise GateError(403, f"this item is assigned to {it['reviewer']}, not {reviewer}")
        if choice not in ("revoke", "keep"):
            raise GateError(400, "choice must be revoke or keep")
        self.run.gate.decide(it["proposal"], reviewer, "approve" if choice == "revoke" else "reject", reason, ack)
        it["status"], it["choice"] = "decided", choice
        return it

    def progress(self) -> dict:
        by: dict[str, dict] = {}
        for it in self.items.values():
            r = by.setdefault(it["reviewer"], {"open": 0, "decided": 0})
            r["decided" if it["status"] == "decided" else "open"] += 1
        done = sum(v["decided"] for v in by.values())
        total = len(self.items)
        return {"total": total, "decided": done, "pct": round(100 * done / total) if total else 0, "by_reviewer": by}

    def bundle(self) -> dict:
        rows = []
        for fid, it in self.items.items():
            f = self.run.findings[fid]
            p = self.run.gate.proposals[it["proposal"]]
            ev = [{**e, "replays": replay(e)} for e in f["evidence"]]
            rows.append({"finding": {k: f[k] for k in ("id", "cls", "loc", "title", "severity", "why", "verification")},
                         "evidence": ev, "reviewer": it["reviewer"], "status": it["status"],
                         "proposal": {k: p.get(k) for k in ("id", "text", "action", "status", "decision", "simulation")}})
        body = {"run": self.run.id, "tenant": "sample-tenant", "progress": self.progress(), "items": rows,
                "audit": self.run.gate.audit.entries, "chain_head": self.run.gate.audit.head(),
                "chain_ok": Audit.verify(self.run.gate.audit.entries),
                "evidence_replayed": all(e["replays"] for r in rows for e in r["evidence"])}
        return {**body, "sha256": hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()}

    def markdown(self) -> str:
        b = self.bundle()
        out = [f"# Access review evidence: run {b['run']}", "",
               f"Decided {b['progress']['decided']} of {b['progress']['total']} items. Audit chain head `{b['chain_head']}` "
               f"(chain verifies: {b['chain_ok']}). Every evidence item replays to the recorded digest: {b['evidence_replayed']}.", ""]
        for r in b["items"]:
            f, p = r["finding"], r["proposal"]
            out += [f"## {f['id']} [{f['severity']}] {f['title']} ({f['loc']})", f"- Why: {f['why']}",
                    f"- Verification: {f['verification']['verdict']}: {f['verification']['reason']}",
                    f"- Proposed: {p['text']} ({p['status']}), reviewer {r['reviewer']}"]
            out += [f"- Evidence: `{e['tool']}({json.dumps(e['args'])})` digest `{e['digest']}`: {e['note']}" for e in r["evidence"]]
            out.append("")
        out += [f"Bundle sha256: `{b['sha256']}`", ""]
        return "\n".join(out)
