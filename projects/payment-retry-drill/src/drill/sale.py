"""A card sale under retries: each safeguard can be switched off to see which failure it was holding back."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass

CARD = "4111111111111111"  # the public test number, never a real card

SAFEGUARDS = {
    "claim": "Claim the retry key in the database before calling the processor",
    "pass_key": "Send the same key to the processor",
    "fingerprint": "Refuse a retry key that comes back with a different amount",
    "recover": "A retry of an unfinished sale asks the processor what happened, then books it",
    "mask": "Log only the last four digits of the card",
}


class Timeout(Exception):
    pass


class Unavailable(Exception):
    pass


class Processor:
    """Stand-in for the card processor. It remembers a key only if the sale sends one."""

    def __init__(self) -> None:
        self.charges: list[dict] = []
        self.faults: list[str] = []

    def find(self, key: str) -> dict | None:
        return next((c for c in self.charges if c["key"] == key), None)

    def charge(self, key: str | None, cents: int) -> dict:
        fault = self.faults.pop(0) if self.faults else ""
        if fault == "down":
            raise Unavailable
        hit = self.find(key) if key else None
        if not hit:
            hit = {"id": f"ch_{len(self.charges) + 1}", "key": key, "cents": cents}
            self.charges.append(hit)
        if fault == "lost_reply":
            raise Timeout
        return hit


@dataclass(frozen=True)
class Answer:
    status: str
    cents: int
    text: str


class Register:
    def __init__(self, on: frozenset[str]) -> None:
        self.on = on
        self.processor = Processor()
        self.trace: list[str] = []
        self.log: list[str] = []
        self.db = sqlite3.connect(":memory:")
        unique = " PRIMARY KEY" if "claim" in on else ""
        self.db.execute(f"CREATE TABLE sales(key TEXT{unique}, cents INTEGER, charge TEXT, state TEXT)")
        self.db.execute("CREATE TABLE ledger(key TEXT, cents INTEGER, charge TEXT)")

    def sale(self, key: str, cents: int) -> Iterator[None]:
        """Yields once, just before the processor call, so a second request can be run in that gap."""
        card = f"**** {CARD[-4:]}" if "mask" in self.on else CARD
        self.log.append(f"sale key={key} cents={cents} card={card}")
        row = self.db.execute("SELECT cents, charge, state FROM sales WHERE key=?", (key,)).fetchone()
        if row:
            if "fingerprint" in self.on and row[0] != cents:
                return self._say(Answer("rejected", cents, "This key was already used for another amount."))
            if row[1]:
                return self._say(Answer("approved", row[0], f"Receipt repeated for {row[1]}."))
            if "claim" in self.on:
                if "recover" not in self.on or row[2] == "calling":
                    return self._say(Answer("pending", cents, "Still in progress. Try again later."))
                found = self.processor.find(key)
                if found:
                    self.trace.append(f"Processor says {found['id']} was approved; booking it now.")
                    return self._book(key, found)
        elif "claim" in self.on:
            self.db.execute("INSERT INTO sales VALUES(?,?,NULL,'calling')", (key, cents))
        yield
        self.trace.append(f"Calling the processor for {money(cents)}" + (" with the key." if "pass_key" in self.on else " without a key."))
        try:
            charge = self.processor.charge(key if "pass_key" in self.on else None, cents)
        except Timeout:
            self._release(key)
            return self._say(Answer("unknown", cents, "No reply from the processor in time."))
        except Unavailable:
            self._release(key)
            return self._say(Answer("error", cents, "Processor unavailable. Nothing was charged."))
        if "claim" not in self.on:
            # check-then-act: nothing is written until the processor has answered
            self.db.execute("INSERT INTO sales VALUES(?,?,NULL,NULL)", (key, cents))
        return self._book(key, charge)

    def _release(self, key: str) -> None:
        self.db.execute("UPDATE sales SET state='open' WHERE key=?", (key,))

    def _book(self, key: str, charge: dict) -> Answer:
        self.db.execute("UPDATE sales SET charge=? WHERE key=?", (charge["id"], key))
        self.db.execute("INSERT INTO ledger VALUES(?,?,?)", (key, charge["cents"], charge["id"]))
        return self._say(Answer("approved", charge["cents"], f"Approved, {charge['id']}."))

    def _say(self, answer: Answer) -> Answer:
        self.trace.append(f"Till sees: {answer.text}")
        return answer

    def ledger(self) -> list[dict]:
        return [{"cents": c, "charge": i} for c, i in self.db.execute("SELECT cents, charge FROM ledger")]


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def finish(run: Iterator[None]) -> Answer:
    while True:
        try:
            next(run)
        except StopIteration as done:
            return done.value
