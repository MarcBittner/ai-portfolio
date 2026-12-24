import copy

import pytest

from slareview.contract import Contract, Review
from slareview.files import parse_tickets
from slareview.tickets import judge

# Support hours are Mon-Fri 08:00-18:00, so one working day is 600 minutes.
CONTRACT = {
    "provider": "Sample provider",
    "timezone": "America/New_York",
    "support_days": [0, 1, 2, 3, 4],
    "support_start": "08:00",
    "support_end": "18:00",
    "holidays": ["2026-11-26", "2026-11-27"],
    "targets": {
        "P1": {"response": 15, "resolution": 240, "around_the_clock": True},
        "P2": {"response": 60, "resolution": 480},
        "P3": {"response": 240, "resolution": 1200},
        "P4": {"response": 480, "resolution": 3000},
    },
    "sla_target": 95,
    "credit_tiers": [{"below": 95, "credit": 5}, {"below": 90, "credit": 10}, {"below": 85, "credit": 15}],
    "question_grace": 30,
    "reopen_days": 7,
    "rates": {"user": 100, "device": 10, "hour": 150, "fixed": {"Network monitoring": 500}},
    "work_orders": {"WO-1": 4},
    "dispute_days": 15,
    "misses_for_exit": 3,
    "window_months": 6,
    "history": [
        {"month": "2026-06", "rate": 96}, {"month": "2026-07", "rate": 97}, {"month": "2026-08", "rate": 93.8},
        {"month": "2026-09", "rate": 95.4}, {"month": "2026-10", "rate": 94.1},
    ],
    "renewal_date": "2027-03-31",
    "notice_days": 90,
    "exit_fee_percent": 50,
    "renewal_months": 12,
}
REVIEW = {"period": "2026-11", "today": "2026-12-07", "invoice_number": "INV-1", "invoice_date": "2026-12-01"}


@pytest.fixture
def terms():
    return copy.deepcopy(CONTRACT)


@pytest.fixture
def run(terms):
    """Judge one ticket from short event rows: (at, by, event, value, ref)."""

    def go(opened, priority, events, reported=("met", "met"), accepted=(), others=(), today=None):
        head = "ticket,opened,priority,requester,summary,reported_response,reported_resolution\n"
        tickets = head + f"T-1,{opened},{priority},a@example.com,Test,{reported[0]},{reported[1]}\n"
        for other in others:
            tickets += f"{other},{opened},P3,a@example.com,Other,met,met\n"
        rows = "ticket,at,by,event,value,ref\n" + "".join(
            "T-1," + ",".join([*e, "", ""][:5]) + "\n" for e in events)
        contract = Contract(**terms)
        review = Review(**{**REVIEW, **({"today": today} if today else {})})
        parsed, errors = parse_tickets(tickets, rows, contract, review)
        assert errors == []
        return judge(parsed[0], contract, review, set(accepted), {t.id for t in parsed}, contract.calendar())

    return go
