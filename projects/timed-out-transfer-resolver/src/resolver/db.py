import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = Path(__file__).with_name("schema.sql").read_text()
AMOUNT = 15000
CORRECT_NUMBER = "+000 555 0199"
# How the simulated provider treats the first request for each household's number.
SAMPLE = ["paid_no_answer", "paid_no_answer", "never_received", "slow", "not_registered"] + ["answers"] * 7


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset() -> None:
    """Rebuild the sample by running last night's batch through the same code the buttons use."""
    from . import payouts

    with connect() as c:
        c.execute(SCHEMA)
        for i, behaviour in enumerate(SAMPLE, start=1):
            number = 1000 + i
            phone = f"+000 555 0{100 + i}"
            note = None
            if behaviour == "not_registered":
                note = f"Field team: the household's number is {CORRECT_NUMBER}."
                c.execute("INSERT INTO provider.accounts (phone) VALUES (%s)", (CORRECT_NUMBER,))
            else:
                c.execute("INSERT INTO provider.accounts VALUES (%s, %s)", (phone, behaviour))
            c.execute("INSERT INTO transfers (household, phone, amount, reference, field_note) "
                      "VALUES (%s, %s, %s, %s, %s)", (f"HH-{number}", phone, AMOUNT, f"FR1-{number}-A", note))
        ids = [r["id"] for r in c.execute("SELECT id FROM transfers ORDER BY id")]
    for transfer_id in ids:
        try:
            payouts.send(transfer_id)
        except payouts.NoAnswer:
            pass
    with connect() as c:
        c.execute("UPDATE transfers SET sent_at = sent_at - interval '9 hours'")
        c.execute("UPDATE events SET at = at - interval '9 hours'")
