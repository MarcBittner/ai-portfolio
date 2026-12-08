"""Build one operational readiness review: checklist, SLO proposal, postmortem links, and the changes that wait for approval."""

from __future__ import annotations

from dataclasses import dataclass, field

from orr import checks, linking, slo
from orr.audit import AuditLog
from orr.data import SERVICES


@dataclass
class Review:
    id: str
    service: str
    kind: str = "review"
    payload: dict = field(default_factory=dict)
    actions: list[dict] = field(default_factory=list)
    audit: AuditLog = field(default_factory=AuditLog)
    narration: dict | None = None


def build(sid: str, run_id: str) -> Review:
    s = SERVICES[sid]
    r = checks.review(sid)
    proposal = slo.propose(sid)
    gaps = []
    for i in r["items"]:
        if i["status"] in ("fail", "partial"):
            gaps.append({**{k: i[k] for k in ("id", "title", "status", "detail", "blocker", "evidence")}, "postmortems": linking.links_for(i["id"])})
    gaps.sort(key=lambda g: (g["status"] != "fail", not g["blocker"], g["id"]))
    rev = Review(run_id, sid)
    rev.payload = {"service": {k: s[k] for k in ("id", "name", "summary", "tier", "tenancy", "deps")}, "review": r, "slo": proposal, "gaps": gaps}
    rev.audit.add("agent", "dossier_read", {"service": sid})
    rev.audit.add("agent", "checklist_scored", {"checks": len(r["items"]), "verdict": r["verdict"]})
    rev.audit.add("agent", "postmortems_linked", {"gaps": len(gaps), "links": sum(len(g["postmortems"]) for g in gaps)})

    def add(tool, args, why, risk="change"):
        rev.actions.append({"id": f"A{len(rev.actions) + 1}", "tool": tool, "risk": risk, "args": args, "why": why, "status": "awaiting_approval", "effect": ""})

    add("publish_slos", {"service": sid, "slis": [x["name"] for x in proposal["slis"]], "burn_rules": len(proposal["burn_rules"]), "policy_state": proposal["policy"]["state"]},
        "Commit the SLIs, targets, error-budget policy and burn-rate rules to the service's Pulumi stack.")
    if gaps:
        add("open_gap_tickets", {"service": sid, "checks": [g["id"] for g in gaps], "blockers_first": r["blockers"]},
            f"File {len(gaps)} readiness-gap tickets, each linked to its postmortems.")
    if r["verdict"] == "not ready":
        add("hold_launch", {"service": sid, "until": r["blockers"]}, "Hold the launch gate until the blocker checks pass.")
    elif r["verdict"] == "ready with conditions":
        add("schedule_rereview", {"service": sid, "days": 14}, "Book a follow-up review to close the conditions.")
    return rev
