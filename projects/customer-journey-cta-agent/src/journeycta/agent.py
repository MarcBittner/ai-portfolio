"""The agent: it chooses which sources to read from what it has found so far, refuses to act on stale data,
and proposes one Call to Action that cites the records behind it. A person decides whether it is sent."""

import hashlib
import json
import re
import sqlite3
from datetime import date, timedelta

from journeycta import llm
from journeycta.pipeline import STALE_AFTER_HOURS, age_hours

PLAYBOOKS = {
    "Risk": "Escalate open cases, then executive check-in",
    "Onboarding": "Unblock the stalled onboarding step",
    "Renewal": "Renewal preparation and value review",
    "Expansion": "Expansion conversation",
    "Adoption": "Admin training and usage plan",
}
DUE_DAYS = {"High": 2, "Medium": 7, "Low": 14}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def records(db: sqlite3.Connection, account_id: str, source: str) -> list[dict]:
    rows = db.execute("SELECT record_id, body, as_of FROM record WHERE source=? AND account_id=? ORDER BY record_id",
                      (source, account_id))
    return [{"id": r["record_id"], "as_of": r["as_of"], **json.loads(r["body"])} for r in rows]


def investigate(db: sqlite3.Connection, account_id: str) -> dict:
    account = dict(db.execute("SELECT * FROM account WHERE id=?", (account_id,)).fetchone())
    renews_in = (date.fromisoformat(account["renewal_date"]) - date.today()).days
    steps, findings, evidence = [], {}, []

    def step(tool: str, why: str, result: str, ids: list[str]) -> None:
        steps.append({"tool": tool, "why": why, "result": result, "records": ids})

    step("salesforce.account", "Every run starts from the CRM account",
         f"{account['stage']} stage, ${account['arr']:,} ARR, renews in {renews_in} days", [account_id])

    health = records(db, account_id, "success")
    if not health:
        step("gainsight.scorecard", "Health decides what else to read", "No scorecard for this account", [])
        return {"account": account, "steps": steps, "blocked": "Gainsight has no scorecard for this account"}
    h = health[0]
    drop = h["Score30dAgo"] - h["CurrentScore"]
    use = h["ActiveUsers30d"] / h["LicensedSeats"]
    hours = age_hours(h["as_of"])
    step("gainsight.scorecard", "Health decides what else to read",
         f"Score {h['CurrentScore']} (was {h['Score30dAgo']}), {use:.0%} of seats active, synced {hours:.0f}h ago",
         [h["id"]])
    if hours > STALE_AFTER_HOURS:
        return {"account": account, "steps": steps,
                "blocked": f"Gainsight data is {hours / 24:.0f} days old (limit {STALE_AFTER_HOURS} hours)"}
    evidence.append(h["id"])

    cases = [c for c in records(db, account_id, "support") if c["Status"] == "Open"]
    urgent = [c for c in cases if c["Priority"] == "High"]
    step("support.cases", "Open cases change both the CTA type and its priority",
         f"{len(cases)} open, {len(urgent)} high priority", [c["id"] for c in cases])
    evidence += [c["id"] for c in urgent]

    if account["stage"] == "Onboarding":
        plans = records(db, account_id, "onboarding")
        stuck = next((p for p in plans if p["blockedStep"] and p["daysStuck"] > 7), None)
        step("onboarding.plan", "The account is still onboarding",
             f"'{stuck['blockedStep']}' stuck {stuck['daysStuck']} days" if stuck else "No stalled step",
             [p["id"] for p in plans])
        if stuck:
            findings["stuck"] = stuck
            evidence.append(stuck["id"])

    if use < 0.5 or renews_in <= 90:
        courses = records(db, account_id, "training")
        done = [c for c in courses if c["completedAt"]]
        step("training.completions", "Low seat use or a close renewal: check whether admins were trained",
             f"{len(done)} of {len(courses)} enrollments completed", [c["id"] for c in courses])
        findings["untrained"] = [c["course"] for c in courses if not c["completedAt"]]
        evidence += [c["id"] for c in courses if not c["completedAt"]]

    reasons = []
    if drop >= 15 or (len(urgent) >= 2 and renews_in <= 90):
        kind, priority = "Risk", "High"
        reasons.append(f"health fell {drop} points in 30 days, from {h['Score30dAgo']} to {h['CurrentScore']}")
        if urgent:
            reasons.append(f"{len(urgent)} high priority cases are open")
        reasons.append(f"renewal is in {renews_in} days")
    elif "stuck" in findings:
        kind, priority = "Onboarding", "High" if findings["stuck"]["daysStuck"] > 14 else "Medium"
        reasons.append(f"'{findings['stuck']['blockedStep']}' has been stuck {findings['stuck']['daysStuck']} days")
        reasons.append(f"only {h['ActiveUsers30d']} of {h['LicensedSeats']} seats are active")
    elif renews_in <= 90:
        kind, priority = "Renewal", "Medium"
        reasons.append(f"renewal is in {renews_in} days with health {h['CurrentScore']}")
    elif use < 0.5:
        kind, priority = "Adoption", "Medium"
        reasons.append(f"only {h['ActiveUsers30d']} of {h['LicensedSeats']} seats were active in 30 days")
    elif h["CurrentScore"] >= 85 and use >= 0.9:
        kind, priority = "Expansion", "Low"
        reasons.append(f"{use:.0%} of seats are active and health is {h['CurrentScore']}")
    else:
        step("decide", "No rule is met", "No Call to Action. The account needs nothing today.", [])
        return {"account": account, "steps": steps, "blocked": None, "cta": None}
    if findings.get("untrained"):
        reasons.append("training not completed: " + ", ".join(findings["untrained"]))

    step("decide", "Rules pick the type, priority and playbook", f"{priority} priority {kind} CTA", evidence)
    key = hashlib.sha256(f"{account_id}|{kind}|{'|'.join(sorted(evidence))}".encode()).hexdigest()[:16]
    facts = f"{account['name']}: " + "; ".join(reasons) + "."
    summary, by = llm.summarize(EMAIL.sub("[email]", facts), evidence)
    return {"account": account, "steps": steps, "blocked": None, "cta": {
        "key": key, "account_id": account_id, "type": kind, "priority": priority, "playbook": PLAYBOOKS[kind],
        "owner": account["owner"], "due_date": (date.today() + timedelta(days=DUE_DAYS[priority])).isoformat(),
        "summary": summary, "summary_by": by, "evidence": evidence,
    }}


def payloads(cta: dict, account_name: str) -> dict:
    subject = f"{cta['type']}: {account_name}"
    return {
        "gainsight": {"object": "CTA", "Name": subject, "CompanyId": "GS-" + cta["account_id"].split("-")[1],
                      "Type": cta["type"], "Priority": cta["priority"], "Playbook": cta["playbook"],
                      "Owner": cta["owner"], "DueDate": cta["due_date"], "Comments": cta["summary"],
                      "ExternalKey__c": cta["key"]},
        "salesforce": {"object": "Task", "WhatId": cta["account_id"], "Subject": subject,
                       "Priority": "High" if cta["priority"] == "High" else "Normal",
                       "ActivityDate": cta["due_date"], "Description": cta["summary"],
                       "ExternalKey__c": cta["key"]},
    }
