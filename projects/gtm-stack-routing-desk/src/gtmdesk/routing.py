"""Lead stages, routing and SLAs: the rules, what they do to a quarter of leads, and the SOP."""
from statistics import median

from pydantic import BaseModel, Field

from .data import leads

# Rep 3 in every region is on leave.
AWAY_REP = 3


class Rules(BaseModel):
    mql_score: int = Field(60, ge=0, le=100)
    sla_tier1: int = Field(1, ge=1, le=72)
    sla_tier2: int = Field(4, ge=1, le=72)
    sla_tier3: int = Field(24, ge=1, le=96)
    tier1_to_owner: bool = False
    partner_to_manager: bool = False
    skip_away_reps: bool = False
    escalate_missed: bool = False

    def sla(self, tier: int) -> int:
        return (self.sla_tier1, self.sla_tier2, self.sla_tier3)[tier - 1]


def route(lead: dict, rules: Rules) -> tuple[str, str, float]:
    """Owner, the rule that matched, and hours to first touch."""
    lag = lead["lag"]
    if lead["source"] == "Partner referral":
        if rules.partner_to_manager:
            return "Partner manager", "Partner referral goes to the partner manager", 3 * lag
        return "Unassigned queue", "No rule covers partner referrals", 40 * lag
    if lead["tier"] == 1 and rules.tier1_to_owner:
        return f"Account owner {lead['region']}", "Tier 1 goes to the named account owner", 0.7 * lag
    rep = lead["rep"]
    if rep == AWAY_REP and rules.skip_away_reps:
        rep = 1
    owner = f"{lead['region']} rep {rep}"
    if rep == AWAY_REP:
        return owner, "Round robin by region (rep is on leave)", 60 * lag
    return owner, "Round robin by region", 9 * lag


def run(rules: Rules) -> dict:
    everyone = leads()
    rows = []
    for lead in everyone:
        if lead["score"] < rules.mql_score:
            continue
        owner, why, hours = route(lead, rules)
        sla = rules.sla(lead["tier"])
        if rules.escalate_missed and hours > sla:
            hours = min(hours, sla + 2 * lead["lag"])
        sql = hours <= lead["patience"]
        rows.append({"id": lead["id"], "tier": lead["tier"], "source": lead["source"], "score": lead["score"],
                     "owner": owner, "rule": why, "hours": round(hours, 1), "sla": sla, "met": hours <= sla,
                     "sql": sql, "value": lead["value"] if sql else 0})
    met = sum(r["met"] for r in rows)
    return {
        "leads": rows,
        "summary": {
            "leads": len(everyone),
            "mql": len(rows),
            "sql": sum(r["sql"] for r in rows),
            "pipeline": sum(r["value"] for r in rows),
            "within_sla_pct": round(100 * met / len(rows)) if rows else 0,
            "missed_sla": len(rows) - met,
            "median_hours": round(median(r["hours"] for r in rows), 1) if rows else 0,
            "unassigned": sum(r["owner"] == "Unassigned queue" for r in rows),
        },
    }


def sop(rules: Rules) -> str:
    steps = []
    if rules.partner_to_manager:
        steps.append("Source is Partner referral: assign to the partner manager.")
    if rules.tier1_to_owner:
        steps.append("Account tier is 1: assign to the named account owner.")
    steps.append("Otherwise: round robin across reps in the lead's region"
                 + (", skipping anyone on leave." if rules.skip_away_reps else "."))
    escalate = ("A lead past its SLA is reassigned to the on-call rep and the sales lead is told."
                if rules.escalate_missed else "A missed SLA is reported weekly. Nothing is reassigned.")
    routing = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
    return f"""# Inbound lead handling SOP

## Stages
- Lead: any new person or account signal.
- MQL: lead score of {rules.mql_score} or more.
- SQL: the owner has had a first conversation and accepted it.

## Routing (first match wins)
{routing}

## First-touch SLA
| Account tier | Hours to first touch |
|---|---|
| 1 | {rules.sla_tier1} |
| 2 | {rules.sla_tier2} |
| 3 | {rules.sla_tier3} |

## Missed SLA
{escalate}

## Salesforce build notes
- Record-triggered flow on Lead, after save, when Score__c >= {rules.mql_score} and Status changes.
- Decision elements in the order above; stamp Routed_At__c and First_Touch_At__c.
- Validation rule, blocks closing a lead with no reason:
  `AND(ISPICKVAL(Status, "Disqualified"), ISBLANK(TEXT(Disqualify_Reason__c)))`
"""


def skill(rules: Rules) -> str:
    return f"""---
name: lead-handling
description: Answer who owns an inbound lead, how fast it must be touched and what stage it is in.
---

Use these rules. If a question is not covered, say so and name marketing operations as the owner.

{sop(rules)}"""
