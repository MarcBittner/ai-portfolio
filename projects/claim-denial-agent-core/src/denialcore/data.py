"""Synthetic denied claims and three customers' one-off workflows. All names, ids and amounts are made up."""

from datetime import date

TODAY = date(2026, 12, 8)

CLAIMS: dict[str, dict] = {c["id"]: c for c in [
    {"id": "CLM-1001", "customer": "northside", "patient": "P. Alder", "payer": "Meridian Health Plan", "cpt": "99214",
     "dx": "E11.65", "dos": "2026-10-02", "denied": "2026-11-12", "billed": 285.00, "carc": "CO-50",
     "remark": "Service not deemed medically necessary for stated diagnosis.", "covered": True, "auth": "",
     "chart": "Type 2 diabetes with hyperglycemia; A1c 9.4; medication changed; follow-up in 4 weeks.",
     "story": "Medical necessity denial with a chart note that supports it: the agent appeals."},
    {"id": "CLM-1002", "customer": "northside", "patient": "R. Voss", "payer": "Meridian Health Plan", "cpt": "93000",
     "dx": "R07.9", "dos": "2026-06-20", "denied": "2026-07-30", "billed": 140.00, "carc": "CO-29",
     "remark": "The time limit for filing has expired.", "covered": True, "auth": "", "chart": "",
     "story": "Filing deadline long passed: no appeal is possible and the workflow stops."},
    {"id": "CLM-1003", "customer": "bayview", "patient": "T. Okafor", "payer": "Cobalt Mutual", "cpt": "72148",
     "dx": "M54.5", "dos": "2026-10-15", "denied": "2026-11-20", "billed": 2150.00, "carc": "CO-197",
     "remark": "Precertification/authorization absent.", "covered": True, "auth": "AUTH-77120",
     "chart": "Low back pain 8 weeks, failed conservative therapy; MRI lumbar ordered.",
     "story": "Authorization was on file: appeal, but the amount needs a human to approve it."},
    {"id": "CLM-1004", "customer": "bayview", "patient": "S. Lindqvist", "payer": "Cobalt Mutual", "cpt": "99213",
     "dx": "J06.9", "dos": "2026-09-01", "denied": "2026-11-25", "billed": 160.00, "carc": "CO-27",
     "remark": "Expenses incurred after coverage terminated.", "covered": False, "auth": "", "chart": "",
     "story": "Coverage had ended before the visit: the workflow stops at the eligibility check."},
    {"id": "CLM-1005", "customer": "pulse", "patient": "M. Haddad", "payer": "Summit Advantage", "cpt": "99441",
     "dx": "F41.1", "dos": "2026-10-28", "denied": "2026-11-30", "billed": 95.00, "carc": "CO-16",
     "remark": "Claim lacks information needed for adjudication: missing modifier 95.", "covered": True,
     "auth": "", "chart": "", "story": "A coding defect, not a medical dispute: the claim is corrected and resent."},
    {"id": "CLM-1006", "customer": "pulse", "patient": "K. Brandt", "payer": "Summit Advantage", "cpt": "90837",
     "dx": "F33.1", "dos": "2026-11-03", "denied": "2026-12-01", "billed": 210.00, "carc": "CO-18",
     "remark": "Exact duplicate claim/service.", "covered": True, "auth": "", "chart": "",
     "story": "Duplicate of a claim already paid: nothing to appeal."},
    {"id": "CLM-1007", "customer": "pulse", "patient": "D. Nwosu", "payer": "Summit Advantage", "cpt": "99215",
     "dx": "I10", "dos": "2026-09-22", "denied": "2026-11-18", "billed": 410.00, "carc": "CO-50",
     "remark": "Medical necessity not established.", "covered": True, "auth": "",
     "chart": "Hypertension, BP 168/100 on two readings; added second agent; labs ordered.",
     "story": "Same denial type as the first claim, different customer: same core steps, different settings."},
    {"id": "CLM-1008", "customer": "bayview", "patient": "L. Ferreira", "payer": "Cobalt Mutual", "cpt": "97110",
     "dx": "M25.561", "dos": "2026-10-09", "denied": "2026-11-27", "billed": 120.00, "carc": "CO-B99",
     "remark": "Line combined under payer rehab policy RX-114; not separately payable.",
     "covered": True, "auth": "", "chart": "Knee rehab week 3 of 6.",
     "story": "A code the table does not know: the model may only pick a label from the allowed list."},
]}

CUSTOMERS = {
    "northside": "Northside Family Clinic (independent clinic)",
    "bayview": "Bayview Billing Co. (billing company)",
    "pulse": "Pulse Digital Care (digital health)",
}

ONE_OFF_WORKFLOWS: dict[str, list[dict]] = {
    "northside": [
        {"tool": "verify_eligibility"},
        {"tool": "check_timely_filing", "params": {"limit_days": 90}},
        {"tool": "draft_appeal", "params": {"tone": "plain"}},
        {"tool": "human_approval", "params": {"over": 500}},
        {"tool": "submit", "params": {"channel": "portal"}},
    ],
    "bayview": [
        {"tool": "verify_eligibility"},
        {"tool": "check_timely_filing", "params": {"limit_days": 90}},
        {"tool": "check_prior_auth"},
        {"tool": "draft_appeal", "params": {"tone": "formal"}},
        {"tool": "human_approval", "params": {"over": 1500}},
        {"tool": "submit", "params": {"channel": "edi_837"}},
        {"tool": "notify", "params": {"channel": "billing_slack"}},
    ],
    "pulse": [
        {"tool": "verify_eligibility"},
        {"tool": "check_timely_filing", "params": {"limit_days": 180}},
        {"tool": "attach_chart_note"},
        {"tool": "draft_appeal", "params": {"tone": "formal"}},
        {"tool": "human_approval", "params": {"over": 0}},
        {"tool": "submit", "params": {"channel": "api"}},
    ],
}
