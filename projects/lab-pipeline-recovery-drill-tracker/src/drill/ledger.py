"""Append-only evidence log. Each record's hash covers the previous hash, so editing history is detectable."""

from __future__ import annotations

import copy
import hashlib
import json

from drill import engine, narrative

GENESIS = "0" * 64


class Refused(Exception):
    pass


def _digest(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


class Ledger:
    def __init__(self) -> None:
        self.records: list[dict] = []

    def sign(self, drill: dict, reviewer: str, summary: str, owner: str = "", due: str = "") -> dict:
        reviewer, owner, due = reviewer.strip(), owner.strip(), due.strip()
        s = engine.score(drill)
        if not reviewer:
            raise Refused("A reviewer name is required.")
        if reviewer.lower() == drill["operator"].lower():
            raise Refused(f"{drill['operator']} ran this drill and cannot also review it. A second person has to sign.")
        if any(r["drill"] == drill["id"] for r in self.records):
            raise Refused(f"{drill['id']} is already in the evidence log. Records are never overwritten.")
        problems = narrative.verify(drill, summary)
        if problems:
            raise Refused("The summary does not match the drill record: " + "; ".join(problems) + ".")
        if s["actions"] and not (owner and due):
            raise Refused("This drill failed. Name an owner and a due date for the corrective action before signing.")
        if due and due <= engine.TODAY.isoformat():
            raise Refused(f"The due date must be after {engine.TODAY.isoformat()}.")
        body = {
            "n": len(self.records) + 1, "drill": drill["id"], "service": engine.SERVICE[drill["service"]]["name"],
            "date": drill["date"], "scenario": drill["scenario"], "change_ticket": drill["ticket"],
            "operator": drill["operator"], "reviewer": reviewer, "result": s["result"], "rto_min": s["rto_min"],
            "rpo_min": s["rpo_min"], "checks": [{"name": c["name"], "met": c["ok"], "evidence": c["detail"]} for c in s["checks"]],
            "summary": summary,
            "corrective_actions": [{"action": a, "owner": owner, "due": due} for a in s["actions"]],
            "previous_hash": self.records[-1]["hash"] if self.records else GENESIS,
        }
        record = {**body, "hash": _digest(body)}
        self.records.append(record)
        return record


def verify_chain(records: list[dict]) -> dict:
    prev = GENESIS
    for r in records:
        body = {k: v for k, v in r.items() if k != "hash"}
        if r["previous_hash"] != prev or _digest(body) != r["hash"]:
            return {"intact": False, "broken_at": r["n"], "drill": r["drill"], "records": len(records)}
        prev = r["hash"]
    return {"intact": True, "broken_at": None, "drill": None, "records": len(records)}


def tamper_test(records: list[dict]) -> dict:
    """Edits a copy, never the real log."""
    if not records:
        raise Refused("Sign at least one drill first.")
    altered = copy.deepcopy(records)
    target = altered[0]
    before = target["rto_min"]
    target["rto_min"] = max(1, before // 2)
    return {"edit": f"Changed the recovery time on {target['drill']} from {before} to {target['rto_min']} minutes (on a copy).",
            **verify_chain(altered)}


def report(records: list[dict]) -> str:
    chain = verify_chain(records)
    lines = ["# Disaster recovery drill evidence", "",
             f"Records: {chain['records']}. Chain check: {'intact' if chain['intact'] else 'BROKEN at record ' + str(chain['broken_at'])}.",
             "All data is made up.", ""]
    for r in records:
        lines += [f"## {r['n']}. {r['drill']}: {r['service']} ({r['result'].upper()})", "", r["summary"], "",
                  f"- Date: {r['date']}. Scenario: {r['scenario']}. Change ticket: {r['change_ticket']}.",
                  f"- Run by {r['operator']}; reviewed by {r['reviewer']}."]
        lines += [f"- {'Met' if c['met'] else 'NOT MET'}: {c['name']} ({c['evidence']})." for c in r["checks"]]
        lines += [f"- Corrective action, owner {a['owner']}, due {a['due']}: {a['action']}" for a in r["corrective_actions"]]
        lines += [f"- Record hash: `{r['hash']}`", ""]
    return "\n".join(lines)
