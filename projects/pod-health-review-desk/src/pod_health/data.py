"""Synthetic pod: a fictional team of seven building mortgage-origination software."""
from __future__ import annotations

AS_OF = "2026-11-16"

PEOPLE = {
    "priya": {"name": "Priya Nair", "role": "Technical Lead", "start": "2023-02-01", "pto": None},
    "marcus": {"name": "Marcus Obi", "role": "Senior Engineer", "start": "2024-06-10", "pto": None},
    "elena": {"name": "Elena Voss", "role": "Senior Engineer", "start": "2023-09-18", "pto": None},
    "tomas": {"name": "Tomas Reyes", "role": "Engineer", "start": "2025-01-13", "pto": None},
    "dev": {"name": "Dev Patel", "role": "Engineer", "start": "2025-08-04", "pto": None},
    "hana": {"name": "Hana Kobayashi", "role": "Engineer (new hire)", "start": "2026-11-02", "pto": None},
    "sam": {"name": "Sam Whitaker", "role": "Engineer", "start": "2024-11-04", "pto": ["2026-11-11", "2026-11-20"]},
}

ITEMS = [
    {"id": "W-101", "title": "Rate-lock expiry notifications", "owner": "marcus", "status": "in_progress",
     "priority": 2, "started": "2026-11-02", "est_days": 8, "updated": "2026-11-15", "scope_changes": 0,
     "acceptance": True},
    {"id": "W-102", "title": "Underwriting conditions import from the loan system", "owner": "elena",
     "status": "in_progress", "priority": 1, "started": "2026-10-20", "est_days": 20, "updated": "2026-11-07",
     "scope_changes": 1, "acceptance": True},
    {"id": "W-103", "title": "Loan estimate fee-tolerance check", "owner": "tomas", "status": "blocked",
     "priority": 1, "started": "2026-11-03", "est_days": 10, "updated": "2026-11-12", "scope_changes": 1,
     "acceptance": True, "blocked_since": "2026-11-09", "blocked_on": "compliance sign-off on tolerance table"},
    {"id": "W-104", "title": "Document classifier prompt v4 rollout", "owner": "dev", "status": "in_progress",
     "priority": 2, "started": "2026-11-04", "est_days": 12, "updated": "2026-11-14", "scope_changes": 4,
     "acceptance": False},
    {"id": "W-105", "title": "Borrower portal single sign-on", "owner": None, "status": "ready",
     "priority": 1, "started": None, "est_days": 15, "updated": "2026-11-05", "scope_changes": 0,
     "acceptance": True, "ready_since": "2026-11-05"},
    {"id": "W-106", "title": "Aurora minor-version upgrade", "owner": "priya", "status": "blocked",
     "priority": 2, "started": "2026-11-09", "est_days": 5, "updated": "2026-11-10", "scope_changes": 0,
     "acceptance": True, "blocked_since": "2026-11-10", "blocked_on": "cloud vendor maintenance window",
     "unblock_date": "2026-11-18"},
    {"id": "W-107", "title": "Pricing engine cache warm-up", "owner": "sam", "status": "in_progress",
     "priority": 3, "started": "2026-11-04", "est_days": 8, "updated": "2026-11-10", "scope_changes": 0,
     "acceptance": True},
    {"id": "W-108", "title": "Onboarding sandbox seed script", "owner": "hana", "status": "in_progress",
     "priority": 3, "started": "2026-11-03", "est_days": 8, "updated": "2026-11-14", "scope_changes": 0,
     "acceptance": True},
    {"id": "W-109", "title": "Kafka consumer-lag alerts", "owner": "marcus", "status": "in_progress",
     "priority": 2, "started": "2026-10-26", "est_days": 3, "updated": "2026-11-13", "scope_changes": 1,
     "acceptance": True},
    {"id": "W-110", "title": "Appraisal-order webhook retries", "owner": "elena", "status": "done",
     "priority": 2, "started": "2026-10-12", "est_days": 5, "updated": "2026-10-19", "scope_changes": 0,
     "acceptance": True},
    {"id": "W-111", "title": "Escrow disclosure PDF rendering", "owner": "dev", "status": "in_progress",
     "priority": 2, "started": "2026-11-10", "est_days": 10, "updated": "2026-11-15", "scope_changes": 0,
     "acceptance": True},
    {"id": "W-112", "title": "Bulk loan export", "owner": "tomas", "status": "in_progress",
     "priority": 3, "started": "2026-11-12", "est_days": 10, "updated": "2026-11-13", "scope_changes": 0,
     "acceptance": True},
    {"id": "W-113", "title": "Fax intake retirement", "owner": "elena", "status": "in_progress",
     "priority": 3, "started": "2026-09-28", "est_days": 10, "updated": "2026-10-30", "scope_changes": 0,
     "acceptance": True, "deferred_by": "DEC-12 (deferred to Q1 by the pod, product agreed)"},
]

# Evidence for reviews. kind: pr, note, incident, item. signal: + strength, - concern.
EVIDENCE = [
    {"id": "E1", "who": "elena", "date": "2026-10-19", "kind": "item", "signal": "+",
     "text": "Shipped appraisal-order webhook retries (W-110) in 7 days against a 5-day estimate, with a replay test."},
    {"id": "E2", "who": "elena", "date": "2026-11-04", "kind": "pr", "signal": "+",
     "text": "Reviewed 9 pull requests in October, median first response 3 hours."},
    {"id": "E3", "who": "elena", "date": "2026-11-07", "kind": "item", "signal": "-",
     "text": "Underwriting import (W-102) has had no update since 7 November; the loan-system schema question is unanswered."},
    {"id": "E4", "who": "elena", "date": "2026-11-12", "kind": "note", "signal": "-",
     "text": "In the 1:1 she said the loan-system sandbox is unreliable and she has stopped asking for help."},
    {"id": "E5", "who": "tomas", "date": "2026-11-09", "kind": "item", "signal": "-",
     "text": "Fee-tolerance check (W-103) blocked on compliance sign-off since 9 November; he raised it once in standup."},
    {"id": "E6", "who": "tomas", "date": "2026-11-05", "kind": "pr", "signal": "+",
     "text": "Opened 6 pull requests in two weeks, all under 200 lines, none reverted."},
    {"id": "E7", "who": "tomas", "date": "2026-11-12", "kind": "note", "signal": "+",
     "text": "Asked to lead the next compliance-facing feature; said he wants design-doc practice."},
    {"id": "E8", "who": "hana", "date": "2026-11-02", "kind": "item", "signal": "+",
     "text": "Shipped a one-line config change to production on day one (team tradition)."},
    {"id": "E9", "who": "hana", "date": "2026-11-14", "kind": "item", "signal": "+",
     "text": "Seed script (W-108) on track, updated yesterday; first real work was ready before day one."},
    {"id": "E10", "who": "marcus", "date": "2026-11-13", "kind": "incident", "signal": "-",
     "text": "Carried 5 of the 7 after-hours pages in the last 28 days."},
    {"id": "E11", "who": "marcus", "date": "2026-11-13", "kind": "note", "signal": "-",
     "text": "In the 1:1 he said he is tired and has not taken a day off since September."},
    {"id": "E12", "who": "marcus", "date": "2026-11-13", "kind": "item", "signal": "-",
     "text": "Kafka lag alerts (W-109) estimated 3 days, now at 21 days elapsed."},
    {"id": "E13", "who": "dev", "date": "2026-11-14", "kind": "item", "signal": "-",
     "text": "Prompt v4 rollout (W-104) was re-scoped 4 times and has no written acceptance criteria."},
    {"id": "E14", "who": "dev", "date": "2026-11-15", "kind": "pr", "signal": "+",
     "text": "Escrow PDF rendering (W-111) merged two small pull requests this week with tests."},
]

UNFAIR_SAMPLE = (
    "Tomas has an attitude problem and seems lazy about unblocking himself. "
    "He is a great guy, though, and the team likes him. "
    "He raised the blocked fee-tolerance work once in standup [E5]."
)

ONCALL = {"marcus": 5, "priya": 1, "elena": 1}

# Release-gate data: pass counts per run, 40 labelled loan documents per run.
GATE_RUNS = 5
GATE_CASES = 40
GATE_BASELINE = {"name": "prompt v3 (in production)", "passes": [37, 37, 38, 36, 37]}
GATE_CANDIDATES = [
    {"name": "prompt v4", "passes": [39, 38, 39, 33, 38]},
    {"name": "prompt v5", "passes": [40, 39, 40, 39, 39]},
    {"name": "prompt v6", "passes": [37, 38, 37, 37, 37]},
]
