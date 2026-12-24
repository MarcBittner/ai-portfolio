"""The bank, a system of its own: it pays in its own transaction, and its answer can get lost on the way back."""

import time
from dataclasses import dataclass

from psycopg_pool import ConnectionPool


class NoAnswer(Exception):
    """The request went out and nothing came back. The money may or may not have moved."""


class Refused(Exception):
    pass


@dataclass
class Bank:
    pool: ConnectionPool
    behaviour: str = "answers"  # answers, loses_answer (pays first), loses_request (never got it), refuses
    seconds: float = 0.03

    def pay(self, check_id: str, kind: str, amount_cents: int, reference: str | None) -> None:
        """Gives one answer per reference, for good. Without a reference it cannot tell a repeat from a new payment."""
        time.sleep(self.seconds)
        if self.behaviour == "loses_request":
            raise NoAnswer
        with self.pool.connection() as c:
            c.execute(
                "INSERT INTO bank_transfers (check_id, reference, kind, amount_cents, refused) VALUES (%s, %s, %s, %s, %s) "
                "ON CONFLICT (reference) DO NOTHING",
                (check_id, reference, kind, amount_cents, self.behaviour == "refuses"),
            )
        if self.behaviour == "loses_answer":
            raise NoAnswer
        if self.behaviour == "refuses" and reference is None or self.answer(reference) == "refused":
            raise Refused("The account does not take this kind of payment")

    def answer(self, reference: str | None) -> str | None:
        with self.pool.connection() as c:
            row = c.execute("SELECT refused FROM bank_transfers WHERE reference = %s", (reference,)).fetchone()
        return row and ("refused" if row["refused"] else "paid")

    def take_back(self, reference: str) -> None:
        with self.pool.connection() as c:
            c.execute("UPDATE bank_transfers SET returned = true WHERE reference = %s", (reference,))

    def paid(self, check_id: str) -> list[dict]:
        with self.pool.connection() as c:
            return c.execute(
                "SELECT kind, amount_cents FROM bank_transfers WHERE check_id = %s AND NOT refused AND NOT returned ORDER BY id",
                (check_id,),
            ).fetchall()
