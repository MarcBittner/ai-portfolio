from datetime import UTC, datetime, timedelta

import yaml

from slaaudit import contract as contracts
from slaaudit.records import Case, Event

T0 = datetime(2026, 11, 10, 15, 0, tzinfo=UTC)


def at(minute: float) -> datetime:
    return T0 + timedelta(minutes=minute)


def ev(minute, by, event, detail="", reference="", proof=""):
    return Event("C1", at(minute), by, event, detail, reference, proof)


def case(severity="critical", met=True, **kw):
    base = {"id": "C1", "alert_type": "Test alert", "severity": severity, "asset": "LT-1", "asset_class": "laptop",
                "data": "none", "reported_triage": 1, "reported_escalate": None, "reported_met": met}
    return Case(**{**base, **kw})


def terms(**clauses):
    c = contracts.parse(contracts.sample_text())
    return contracts.with_clauses(c, clauses)


def edited(**top):
    raw = yaml.safe_load(contracts.sample_text())
    raw.update(top)
    return contracts.parse(yaml.safe_dump(raw))
