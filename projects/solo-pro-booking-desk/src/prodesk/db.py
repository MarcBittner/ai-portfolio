import os
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import rules

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


seeded_on: date | None = None


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute))


def post(c, payment_id: int, total: int, held: bool) -> None:
    """Balanced legs: money in from the card equals where it went."""
    adv = c.execute("SELECT cents + fee AS owed, holdback_pct FROM advance").fetchone()
    fee = rules.processing_fee(total)
    repay = 0
    if adv and not held:
        repaid = c.execute("SELECT coalesce(-sum(cents), 0) AS n FROM ledger WHERE account = 'advance'").fetchone()["n"]
        repay = max(0, min(adv["owed"] - repaid, total * adv["holdback_pct"] // 100))
    legs = [("card", total), ("fee", -fee), ("advance", -repay), ("held" if held else "you", -(total - fee - repay))]
    for account, cents in legs:
        if cents:
            c.execute("INSERT INTO ledger (payment_id, account, cents) VALUES (%s, %s, %s)", (payment_id, account, cents))


def reset(today: date | None = None) -> None:
    global seeded_on
    today = today or date.today()
    with connect() as c:
        c.execute(SCHEMA)
        seed(c, today)
    seeded_on = today


def seed(c, today: date) -> None:
    rnd = random.Random(7)
    clients = [("Dana Ortiz", "Biscuit", "90026"), ("Marcus Lee", "Juno", "90039"), ("Priya Shah", "Mochi", "90027"),
               ("Sam Carter", "Tank", "90041"), ("Elena Ruiz", "Pepper", "90065"), ("Tom Becker", "Waffles", "90004")]
    for name, pet, zip_ in clients:
        c.execute("INSERT INTO client (name, pet, zip) VALUES (%s, %s, %s)", (name, pet, zip_))
    c.execute("UPDATE client SET waitlist = true WHERE id = 5")
    c.execute("INSERT INTO staff (name) VALUES ('Jo'), ('Riley')")
    c.execute("INSERT INTO resource (name, kind) VALUES ('Grooming van', 'van'), ('Salon table', 'table')")
    for s in [("Full groom", 90, 9500, "van"), ("Bath and brush", 60, 6000, "van"), ("Nail trim", 30, 2500, "table"),
              ("Puppy first visit", 60, 4500, "table")]:
        c.execute("INSERT INTO service (name, minutes, cents, needs) VALUES (%s, %s, %s, %s)", s)
    c.execute("INSERT INTO staff_service SELECT 1, id FROM service")
    c.execute("INSERT INTO staff_service VALUES (2, 2), (2, 3), (2, 4)")

    # Six months of settled card payments: the history that underwriting reads.
    for n, days_ago in enumerate(sorted((rnd.randrange(8, 190) for _ in range(230)), reverse=True)):
        client_id = rnd.choice([1, 2, 3, 4, 5])
        total = rnd.choice([2500, 4500, 6000, 6000, 9500, 9500, 9500, 11500])
        pid = c.execute(
            "INSERT INTO payment (client_id, cents, card, status, disputed, created) "
            "VALUES (%s, %s, 'on_file', 'paid', %s, %s) RETURNING id",
            (client_id, total, n == 60, at(today - timedelta(days=days_ago), 12))).fetchone()["id"]
        post(c, pid, total, held=False)

    def book(client_id, service_id, staff_id, resource_id, starts, minutes, cents, status="booked"):
        c.execute("INSERT INTO appointment (client_id, service_id, staff_id, resource_id, starts, ends, cents, status) "
                  "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                  (client_id, service_id, staff_id, resource_id, starts, starts + timedelta(minutes=minutes), cents,
                   status))

    book(2, 1, 1, 1, at(today, 9), 90, 9500)
    book(3, 3, 2, 2, at(today, 10), 30, 2500)
    book(4, 2, 1, 1, at(today, 11), 60, 6000)
    book(6, 4, 2, 2, at(today, 13), 60, 4500)
    book(1, 1, 1, 1, at(today + timedelta(days=1), 10), 90, 9500)
    book(3, 2, 2, 1, at(today + timedelta(days=1), 13), 60, 6000)
    book(5, 1, 1, 1, at(today - timedelta(days=70), 10), 90, 9500, "done")
    for days, hour in [(2, 9), (3, 14), (4, 11), (9, 10)]:
        book(rnd.choice([2, 4, 6]), 1, 1, 1, at(today + timedelta(days=days), hour), 90, 9500)

    c.execute("INSERT INTO message (client_id, sender, body) VALUES "
              "(1, 'client', 'Hi! Can we move Biscuit to later in the week instead?'), "
              "(2, 'client', 'How much is a nail trim, and do you have anything Friday?')")
    c.execute("INSERT INTO automation VALUES ('remind', true), ('winback', false), ('waitlist', true)")
