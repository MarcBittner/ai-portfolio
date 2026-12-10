"""Fictional bureau feed for one monitoring day. Bureaus deliver at least once, so the feed
carries retries, the same fact from several bureaus and a few events that cannot be posted."""
from __future__ import annotations

AS_OF = "2026-12-10"
SCORE_THRESHOLD = 15

CONSUMERS = {
    "C-101": "Avery K.",
    "C-102": "Jordan P.",
    "C-103": "Riley M.",
    "C-104": "Sam T.",
}

TYPES = {
    "new_inquiry": "new credit inquiry",
    "new_account": "new account opened",
    "address_change": "address change",
    "delinquency": "late payment reported",
    "score_change": "credit score change",
    "dark_web_exposure": "personal data found exposed",
}


def _e(eid, bureau, consumer, typ, subject, reported_on, amount=None, delta=None):
    return {"event_id": eid, "bureau": bureau, "consumer": consumer, "type": typ, "subject": subject,
            "reported_on": reported_on, "amount_cents": amount, "score_delta": delta}


FEED = [
    _e("a-1001", "bureau-a", "C-101", "new_inquiry", "Northwind Bank, N.A.", "2026-12-08"),
    _e("b-2001", "bureau-b", "C-101", "new_inquiry", "NORTHWIND BANK NA", "2026-12-08"),
    _e("a-1002", "bureau-a", "C-102", "new_account", "Harbor Auto Finance LLC", "2026-12-07", amount=2410000),
    _e("a-1001", "bureau-a", "C-101", "new_inquiry", "Northwind Bank, N.A.", "2026-12-08"),
    _e("c-3001", "bureau-c", "C-103", "address_change", "1200 Elm Street Apartment 4, Tulsa OK", "2026-12-09"),
    _e("b-2002", "bureau-b", "C-102", "delinquency", "Summit Card Services", "2026-12-05", amount=18450),
    _e("c-3002", "bureau-c", "C-102", "new_account", "Harbor Auto Finance", "2026-12-07", amount=2410000),
    _e("a-1003", "bureau-a", "C-104", "score_change", "score model v8", "2026-12-09", delta=-6),
    _e("b-2003", "bureau-b", "C-104", "score_change", "score model v8", "2026-12-09", delta=-42),
    _e("c-3003", "bureau-c", "C-109", "new_inquiry", "Lakeview Credit Union", "2026-12-08"),
    _e("a-1004", "bureau-a", "C-103", "dark_web_exposure", "email address in a breach dump", "2026-12-09"),
    _e("b-2002", "bureau-b", "C-102", "delinquency", "Summit Card Services", "2026-12-05", amount=18450),
    _e("c-3004", "bureau-c", "C-101", "new_inquiry", "Northwind Bank", "2026-12-08"),
    _e("a-1005", "bureau-a", "C-101", "new_inquiry", "Northwind Bank", "2026-11-20"),
    _e("b-2004", "bureau-b", "C-103", "delinquency", "", "2026-12-04", amount=9900),
    _e("c-3005", "bureau-c", "C-104", "new_account", "Meridian Student Loans", "2026-12-14", amount=1200000),
    _e("a-1006", "bureau-a", "C-102", "address_change", "88 Bay Rd, Mobile AL", "2026-12-06"),
    _e("b-2005", "bureau-b", "C-102", "address_change", "88 Bay Road, Mobile, AL", "2026-12-06"),
    _e("c-3006", "bureau-c", "C-103", "dark_web_exposure", "Email address in a breach dump", "2026-12-09"),
    _e("a-1004", "bureau-a", "C-103", "dark_web_exposure", "email address in a breach dump", "2026-12-09"),
]

CRASH_AT = 8
