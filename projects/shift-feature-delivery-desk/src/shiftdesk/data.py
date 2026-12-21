from __future__ import annotations

REQUESTS = [
    {
        "id": "same-day-pay",
        "source": "Worker survey and support tickets",
        "ask": "Workers want to see what a shift paid and cash out the day it ends instead of waiting for the weekly run.",
        "metric": {"name": "Finished shifts cashed out within 24 h (%)", "baseline": 22, "target": 40, "higher_is_better": True},
        "guardrail": {"name": "Payout failures per 1,000", "limit": 4},
        "pieces": [
            {"name": "Per-shift earnings summary in the app", "layer": "frontend", "days": 2, "value": 4, "need": True, "requires": []},
            {"name": "Cash-out button that shows the fee first", "layer": "frontend", "days": 2, "value": 5, "need": True, "requires": ["Payout endpoint with idempotency key"]},
            {"name": "Payout endpoint with idempotency key", "layer": "backend", "days": 3, "value": 5, "need": True, "requires": []},
            {"name": "Weekly earnings chart", "layer": "frontend", "days": 3, "value": 2, "need": False, "requires": []},
            {"name": "Earnings prediction model", "layer": "data", "days": 8, "value": 3, "need": False, "requires": []},
            {"name": "Push message when pay lands", "layer": "backend", "days": 2, "value": 3, "need": False, "requires": []},
        ],
    },
    {
        "id": "rebook-crew",
        "source": "Business account calls",
        "ask": "Managers want to book the workers who did well last week again without posting every shift from scratch.",
        "metric": {"name": "Shifts booked from a past crew (%)", "baseline": 8, "target": 25, "higher_is_better": True},
        "guardrail": {"name": "No-show rate (%)", "limit": 6},
        "pieces": [
            {"name": "Past-crew list with ratings", "layer": "backend", "days": 2, "value": 4, "need": True, "requires": []},
            {"name": "Invite-again action on a posted shift", "layer": "frontend", "days": 3, "value": 5, "need": True, "requires": ["Past-crew list with ratings"]},
            {"name": "Worker accept or decline screen", "layer": "frontend", "days": 2, "value": 4, "need": True, "requires": []},
            {"name": "Favourite workers across locations", "layer": "backend", "days": 4, "value": 2, "need": False, "requires": ["Past-crew list with ratings"]},
            {"name": "Automatic backfill when someone declines", "layer": "backend", "days": 6, "value": 4, "need": False, "requires": ["Worker accept or decline screen"]},
            {"name": "Crew reliability score", "layer": "data", "days": 7, "value": 3, "need": False, "requires": ["Past-crew list with ratings"]},
        ],
    },
    {
        "id": "cancel-reason",
        "source": "Support ticket themes",
        "ask": "Workers open tickets because a shift vanished and the app does not say why.",
        "metric": {"name": "Cancellation tickets per 1,000 shifts", "baseline": 31, "target": 15, "higher_is_better": False},
        "guardrail": {"name": "Shift fill rate dip (points)", "limit": 2},
        "pieces": [
            {"name": "Reason code on every cancellation", "layer": "backend", "days": 2, "value": 5, "need": True, "requires": []},
            {"name": "Cancellation card in the shift list", "layer": "frontend", "days": 2, "value": 5, "need": True, "requires": ["Reason code on every cancellation"]},
            {"name": "One-tap rebook of a similar shift", "layer": "frontend", "days": 4, "value": 4, "need": False, "requires": ["Reason code on every cancellation"]},
            {"name": "Support console view of cancellations", "layer": "frontend", "days": 3, "value": 3, "need": False, "requires": ["Reason code on every cancellation"]},
            {"name": "Cancellation trend report", "layer": "data", "days": 5, "value": 2, "need": False, "requires": ["Reason code on every cancellation"]},
        ],
    },
    {
        "id": "weekend-fill",
        "source": "Leadership dashboard",
        "ask": "Weekend shifts fill later and less often than weekday shifts, and businesses notice.",
        "metric": {"name": "Weekend shifts filled 24 h ahead (%)", "baseline": 54, "target": 70, "higher_is_better": True},
        "guardrail": {"name": "Wage cost per filled shift (% over plan)", "limit": 5},
        "pieces": [
            {"name": "Weekend fill dashboard by region", "layer": "frontend", "days": 3, "value": 3, "need": True, "requires": ["Fill-rate query by day and region"]},
            {"name": "Fill-rate query by day and region", "layer": "data", "days": 2, "value": 4, "need": True, "requires": []},
            {"name": "Nudge to nearby workers on unfilled shifts", "layer": "backend", "days": 4, "value": 5, "need": True, "requires": []},
            {"name": "Suggested pay bump for hard shifts", "layer": "backend", "days": 5, "value": 4, "need": False, "requires": ["Fill-rate query by day and region"]},
            {"name": "Demand forecast per region", "layer": "data", "days": 9, "value": 3, "need": False, "requires": ["Fill-rate query by day and region"]},
        ],
    },
]

BOARD = [
    {"name": "Same-day pay", "request": "same-day-pay", "stage": "build", "owner": "Priya", "design_reviewed": True, "rollback": True,
     "flag": False, "tests_pass": True, "done": ["Per-shift earnings summary in the app"], "rollout_pct": 0, "observed": None},
    {"name": "Rebook past crew", "request": "rebook-crew", "stage": "design", "owner": "", "design_reviewed": False, "rollback": False,
     "flag": False, "tests_pass": False, "done": [], "rollout_pct": 0, "observed": None},
    {"name": "Cancellation reasons", "request": "cancel-reason", "stage": "iterate", "owner": "Dev", "design_reviewed": True, "rollback": True,
     "flag": True, "tests_pass": True, "done": ["Reason code on every cancellation", "Cancellation card in the shift list"], "rollout_pct": 25,
     "observed": {"metric": 24, "guardrail": 0.8}},
]
