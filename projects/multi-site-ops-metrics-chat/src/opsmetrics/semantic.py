"""The curated semantic layer: the only things a question can reach. Every metric is a ratio or sum of columns; nothing else is queryable."""

from __future__ import annotations

METRICS: dict[str, dict] = {
    "production": {"sql": "sum(production)", "kind": "money", "desc": "Gross production billed, in dollars."},
    "collections": {"sql": "sum(collections)", "kind": "money", "desc": "Cash collected, in dollars."},
    "collection_rate": {"sql": "1.0*sum(collections)/sum(production)", "kind": "pct", "desc": "Collections divided by production."},
    "appointments": {"sql": "sum(appointments)", "kind": "count", "desc": "Scheduled appointments."},
    "no_show_rate": {"sql": "1.0*sum(no_shows)/sum(appointments)", "kind": "pct", "desc": "No-shows divided by scheduled appointments."},
    "new_patients": {"sql": "sum(new_patients)", "kind": "count", "desc": "First visits in the period (a count, never names)."},
    "claim_denial_rate": {"sql": "1.0*sum(denied_claims)/sum(claims)", "kind": "pct", "desc": "Denied insurance claims divided by claims submitted."},
    "ar_over_90_share": {"sql": "1.0*sum(ar_over_90)/sum(ar_total)", "kind": "pct", "desc": "Share of accounts receivable older than 90 days."},
    "chair_utilization": {"sql": "1.0*sum(chair_hours_used)/sum(chair_hours_open)", "kind": "pct", "desc": "Chair hours used divided by chair hours open."},
    "overtime_share": {"sql": "1.0*sum(overtime_hours)/sum(payroll_hours)", "kind": "pct", "desc": "Overtime hours divided by all paid hours."},
}
DIMENSIONS = {"practice": "p.name", "state": "p.state", "month": "f.month"}
STATE_CODES = ("TX", "OK", "CO", "MO", "IA", "NE", "TN", "AZ")
MAX_LIMIT = 20
