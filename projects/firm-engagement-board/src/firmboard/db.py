import os
from datetime import date, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = Path(__file__).with_name("schema.sql").read_text()

TEMPLATES = {
    "Business tax return": [("Collect year-end records", 1, True), ("Reconcile books to bank", 4, True),
                            ("Prepare return", 6, False), ("Partner review", 2, False), ("E-file and deliver", 1, False)],
    "Monthly bookkeeping close": [("Collect statements", 0.5, True), ("Categorize and reconcile", 3, True),
                                  ("Review variances", 1, False), ("Send financial package", 0.5, False)],
    "Individual tax return": [("Collect tax forms", 0.5, True), ("Prepare return", 3, False),
                              ("Review", 1, False), ("Get e-file signature", 0.5, False)],
}

STAFF = [("Priya N.", 225, 30), ("Daniel R.", 150, 34), ("Mei L.", 110, 36)]

# client, contact, service, owner, due in days, tasks done, documents (name, days ago requested, received), hours
BOOK = [
    ("Alder Dental Group", "Sam", "Business tax return", 1, 5, 0,
     [("December bank statement", 12, False), ("Fixed asset list", 12, False), ("Payroll summary", 12, True)], 1.5),
    ("Birch & Sons Roofing", "Jo", "Monthly bookkeeping close", 3, 9, 2, [("Card statement", 6, True)], 3.5),
    ("Cedar Street Cafe", "Ana", "Monthly bookkeeping close", 2, -2, 1,
     [("Point of sale export", 10, False)], 1.0),
    ("Dogwood Design Studio", "Lee", "Business tax return", 2, 24, 2,
     [("Loan statement", 9, True)], 5.0),
    ("The Elm Family", "Chris", "Individual tax return", 3, 4, 2, [("W-2", 14, True)], 3.0),
    ("Fir Property Partners", "Morgan", "Individual tax return", 1, 30, 4, [("1099-INT", 20, True)], 4.5),
]


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset(today: date | None = None) -> None:
    today = today or date.today()
    with connect() as c:
        c.execute(SCHEMA)
        for s in STAFF:
            c.execute("INSERT INTO staff (name, hourly_rate, weekly_hours) VALUES (%s,%s,%s)", s)
        for name, contact, service, owner, due, done, docs, hours in BOOK:
            cid = c.execute("INSERT INTO clients (name, contact) VALUES (%s,%s) RETURNING id", (name, contact)).fetchone()
            eid = c.execute(
                "INSERT INTO engagements (client_id, owner_id, service, due) VALUES (%s,%s,%s,%s) RETURNING id",
                (cid["id"], owner, service, today + timedelta(days=due))).fetchone()["id"]
            for i, (title, est, needs) in enumerate(TEMPLATES[service]):
                c.execute("INSERT INTO tasks (engagement_id, position, title, estimate_hours, needs_documents, done) "
                          "VALUES (%s,%s,%s,%s,%s,%s)", (eid, i, title, est, needs, i < done))
            for doc, ago, received in docs:
                c.execute("INSERT INTO document_requests (engagement_id, name, requested, received) VALUES (%s,%s,%s,%s)",
                          (eid, doc, today - timedelta(days=ago), today if received else None))
            c.execute("INSERT INTO time_entries (engagement_id, staff_id, hours, note) VALUES (%s,%s,%s,%s)",
                      (eid, owner, hours, "Work to date"))
