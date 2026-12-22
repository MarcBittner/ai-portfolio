"""Nightly hygiene: stage-gated completion checks. Rules only, no model."""

# (stage that first requires it, label, field, test)
CHECKS = [
    (1, "Account named", "account", "set"),
    (1, "Opportunity owner", "owner", "set"),
    (1, "Amount entered", "amount", "positive"),
    (1, "New annual value entered", "iacv", "positive"),
    (1, "Close date in the future", "close_in_days", "positive"),
    (1, "Forecast category set", "forecast_category", "set"),
    (1, "Use case recorded", "use_case", "set"),
    (1, "Lead source", "lead_source", "set"),
    (1, "Next step written", "next_step", "set"),
    (1, "Next step dated in the future", "next_step_in_days", "positive"),
    (1, "Buyer activity in the last 14 days", "days_since_activity", "max14"),
    (1, "Primary contact", "primary_contact", "set"),
    (2, "Pain written in the buyer's words", "pain", "set"),
    (2, "Cluster count", "clusters", "positive"),
    (2, "Node or site count", "sites", "positive"),
    (2, "Current platform", "current_platform", "set"),
    (2, "Target environment", "target_env", "set"),
    (2, "Champion contact linked", "champion", "set"),
    (2, "Success metric", "metric", "set"),
    (2, "Competitor field filled", "competitor", "set"),
    (2, "Deployment constraints noted", "constraints", "set"),
    (2, "Partner or direct", "route", "set"),
    (2, "Discovery call logged", "discovery_logged", "true"),
    (3, "Technical validation plan", "poc_plan", "set"),
    (3, "Proof of concept exit criteria", "poc_criteria", "set"),
    (3, "Solutions engineer assigned", "se_owner", "set"),
    (3, "Integration list", "integrations", "set"),
    (3, "Security review scheduled", "security_review", "set"),
    (3, "Economic buyer contact linked", "economic_buyer", "set"),
    (3, "Decision criteria", "decision_criteria", "set"),
    (3, "Decision process", "decision_process", "set"),
    (3, "Two or more buyer contacts", "contact_count", "min2"),
    (3, "Stage age under 45 days", "stage_age_days", "max45"),
    (3, "Close date moved fewer than 3 times", "close_date_pushes", "max2"),
    (4, "Business case attached", "business_case", "true"),
    (4, "Economic buyer met", "eb_met", "true"),
    (4, "Budget source", "budget_source", "set"),
    (4, "Quantified value", "value_estimate", "positive"),
    (4, "Coach contact linked", "coach", "set"),
    (4, "Three or more buyer contacts", "contact_count", "min3"),
    (4, "Quote issued", "quote_issued", "true"),
    (4, "Mutual action plan", "action_plan", "true"),
    (4, "Compelling event dated", "event_date", "set"),
    (5, "Procurement contact", "procurement_contact", "set"),
    (5, "Legal review started", "legal_started", "true"),
    (5, "Paper process written", "paper_process", "set"),
    (5, "Signer identified", "signer", "set"),
    (5, "Proof of concept passed", "poc_passed", "true"),
    (5, "Security review passed", "security_passed", "true"),
    (5, "Order form sent", "order_form_sent", "true"),
]

TESTS = {
    "set": lambda v: v not in (None, "", []),
    "true": lambda v: v is True,
    "positive": lambda v: v is not None and v > 0,
    "max14": lambda v: v is not None and v <= 14,
    "max45": lambda v: v is not None and v <= 45,
    "max2": lambda v: v is not None and v <= 2,
    "min2": lambda v: v is not None and v >= 2,
    "min3": lambda v: v is not None and v >= 3,
}


def run(deal):
    due = [c for c in CHECKS if c[0] <= deal["stage"]]
    failed = [{"check": label, "field": field, "since_stage": gate}
              for gate, label, field, test in due if not TESTS[test](deal.get(field))]
    return {"score": round(100 * (len(due) - len(failed)) / len(due)), "due": len(due), "failed": failed}
