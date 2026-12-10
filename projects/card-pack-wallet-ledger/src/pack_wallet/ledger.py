"""Double-entry wallet ledger in SQLite. Amounts are integer cents; debits positive, credits negative."""

from __future__ import annotations

import json
import random
import sqlite3
from contextlib import contextmanager

PROCESSOR = "asset:processor"
SALES = "revenue:pack_sales"
BUYBACKS = "expense:buybacks"
FEES = "expense:processor_fees"
RECEIVABLE = "asset:chargeback_receivable"

PACKS = {"starter": ("Starter pack", 1000), "elite": ("Elite pack", 2500)}
CARDS = [
    ("Holo fox, 1st edition", 4200),
    ("Rookie guard, numbered /99", 2100),
    ("Pirate captain, alt art", 1400),
    ("Thunder mouse, reverse holo", 700),
    ("Bench forward, base", 300),
    ("Deckhand, base", 150),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS txn(
  id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, kind TEXT NOT NULL,
  request TEXT NOT NULL, result TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS entry(
  id INTEGER PRIMARY KEY, txn_id INTEGER NOT NULL REFERENCES txn(id),
  account TEXT NOT NULL, cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS card(
  id INTEGER PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL,
  buyback_cents INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'vaulted');
CREATE TABLE IF NOT EXISTS withdrawal(
  id TEXT PRIMARY KEY, owner TEXT NOT NULL, cents INTEGER NOT NULL, state TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS entry_no_update BEFORE UPDATE ON entry
  BEGIN SELECT RAISE(ABORT, 'ledger entries are append-only'); END;
CREATE TRIGGER IF NOT EXISTS entry_no_delete BEFORE DELETE ON entry
  BEGIN SELECT RAISE(ABORT, 'ledger entries are append-only'); END;
"""


class Refused(Exception):
    pass


def wallet(user: str) -> str:
    return f"liability:wallet:{user}"


def pending(user: str) -> str:
    return f"liability:withdrawal_pending:{user}"


def money(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}${abs(cents) / 100:,.2f}"


class Ledger:
    def __init__(self, path: str):
        self.path = path
        with self._connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        try:
            yield db
        finally:
            db.close()

    @contextmanager
    def _write(self):
        # IMMEDIATE takes the write lock before the balance is read, so two buyers cannot both pass the check.
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")

    def _once(self, key: str, kind: str, request: dict, work) -> dict:
        """Run `work` exactly once per idempotency key; a retry gets the first result back."""
        body = json.dumps(request, sort_keys=True)
        with self._write() as db:
            seen = db.execute("SELECT kind, request, result FROM txn WHERE key=?", (key,)).fetchone()
            if seen:
                if (seen[0], seen[1]) != (kind, body):
                    raise Refused("same idempotency key sent with a different request")
                return {**json.loads(seen[2]), "replayed": True}
            lines, result = work(db)
            if sum(c for _, c in lines) != 0:
                raise Refused("journal does not balance")
            txn_id = db.execute(
                "INSERT INTO txn(key, kind, request, result) VALUES(?,?,?,?)",
                (key, kind, body, json.dumps(result)),
            ).lastrowid
            db.executemany(
                "INSERT INTO entry(txn_id, account, cents) VALUES(?,?,?)",
                [(txn_id, a, c) for a, c in lines],
            )
            return {**result, "replayed": False}

    @staticmethod
    def _balance(db, account: str) -> int:
        return db.execute(
            "SELECT COALESCE(SUM(cents),0) FROM entry WHERE account=?", (account,)
        ).fetchone()[0]

    def _spendable(self, db, user: str) -> int:
        return -self._balance(db, wallet(user))

    def deposit(self, key: str, user: str, cents: int) -> dict:
        if cents <= 0:
            raise Refused("deposit must be positive")

        def work(db):
            return [(PROCESSOR, cents), (wallet(user), -cents)], {"deposited": cents}

        return self._once(key, "deposit", {"user": user, "cents": cents}, work)

    def buy_pack(self, key: str, user: str, pack: str) -> dict:
        if pack not in PACKS:
            raise Refused("unknown pack")
        price = PACKS[pack][1]

        def work(db):
            have = self._spendable(db, user)
            if have < price:
                raise Refused(f"not enough funds: wallet has {money(have)}, pack costs {money(price)}")
            name, value = random.Random(key).choices(CARDS, weights=[2, 5, 10, 20, 30, 33])[0]
            card = db.execute(
                "INSERT INTO card(owner, name, buyback_cents) VALUES(?,?,?)", (user, name, value)
            ).lastrowid
            return [(wallet(user), price), (SALES, -price)], {
                "card_id": card, "card": name, "buyback_cents": value,
            }

        return self._once(key, "buy_pack", {"user": user, "pack": pack}, work)

    def sell_back(self, key: str, user: str, card_id: int) -> dict:
        def work(db):
            row = db.execute(
                "SELECT buyback_cents, state, name FROM card WHERE id=? AND owner=?", (card_id, user)
            ).fetchone()
            if not row:
                raise Refused("no such card in your vault")
            if row[1] != "vaulted":
                raise Refused(f"card is already {row[1].replace('_', ' ')}")
            db.execute("UPDATE card SET state='sold_back' WHERE id=?", (card_id,))
            return [(BUYBACKS, row[0]), (wallet(user), -row[0])], {"sold": row[2], "paid": row[0]}

        return self._once(key, "sell_back", {"user": user, "card_id": card_id}, work)

    def ship(self, key: str, user: str, card_id: int) -> dict:
        def work(db):
            done = db.execute(
                "UPDATE card SET state='shipped' WHERE id=? AND owner=? AND state='vaulted'",
                (card_id, user),
            ).rowcount
            if not done:
                raise Refused("card is not in your vault")
            return [], {"shipped": card_id}

        return self._once(key, "ship", {"user": user, "card_id": card_id}, work)

    def withdraw(self, key: str, user: str, cents: int) -> dict:
        if cents <= 0:
            raise Refused("withdrawal must be positive")

        def work(db):
            have = self._spendable(db, user)
            if have < cents:
                raise Refused(f"not enough funds: wallet has {money(have)}")
            wid = f"wd_{key}"
            db.execute("INSERT INTO withdrawal VALUES(?,?,?,'pending')", (wid, user, cents))
            return [(wallet(user), cents), (pending(user), -cents)], {"withdrawal_id": wid}

        return self._once(key, "withdraw", {"user": user, "cents": cents}, work)

    def settle_withdrawal(self, key: str, wid: str) -> dict:
        def work(db):
            row = db.execute(
                "SELECT owner, cents, state FROM withdrawal WHERE id=?", (wid,)
            ).fetchone()
            if not row or row[2] != "pending":
                raise Refused("withdrawal is not pending")
            db.execute("UPDATE withdrawal SET state='paid' WHERE id=?", (wid,))
            return [(pending(row[0]), row[1]), (PROCESSOR, -row[1])], {"paid": wid}

        return self._once(key, "settle_withdrawal", {"withdrawal_id": wid}, work)

    def adjust(self, key: str, kind: str, lines: list[tuple[str, int]]) -> dict:
        """A correcting journal. History is never edited."""

        def work(db):
            return lines, {"posted": kind}

        return self._once(key, kind, {"lines": lines}, work)

    def balance(self, account: str) -> int:
        with self._connect() as db:
            return self._balance(db, account)

    def deposits(self) -> dict[str, tuple[str, int]]:
        with self._connect() as db:
            rows = db.execute("SELECT key, request FROM txn WHERE kind='deposit'").fetchall()
        return {k: (json.loads(r)["user"], json.loads(r)["cents"]) for k, r in rows}

    def withdrawals(self) -> dict[str, dict]:
        with self._connect() as db:
            rows = db.execute("SELECT id, owner, cents, state FROM withdrawal").fetchall()
        return {i: {"user": o, "cents": c, "state": s} for i, o, c, s in rows}

    def has_key(self, key: str) -> bool:
        with self._connect() as db:
            return db.execute("SELECT 1 FROM txn WHERE key=?", (key,)).fetchone() is not None

    def snapshot(self, user: str) -> dict:
        with self._connect() as db:
            accounts = db.execute(
                "SELECT account, SUM(cents) FROM entry GROUP BY account ORDER BY account"
            ).fetchall()
            cards = db.execute(
                "SELECT id, name, buyback_cents, state FROM card WHERE owner=? ORDER BY id DESC",
                (user,),
            ).fetchall()
            journal = db.execute(
                "SELECT t.id, t.key, t.kind, e.account, e.cents FROM txn t "
                "JOIN entry e ON e.txn_id=t.id ORDER BY t.id DESC, e.id LIMIT 24"
            ).fetchall()
            unbalanced = db.execute(
                "SELECT COUNT(*) FROM (SELECT txn_id FROM entry GROUP BY txn_id HAVING SUM(cents)<>0)"
            ).fetchone()[0]
            count = db.execute("SELECT COUNT(*) FROM txn").fetchone()[0]
        debits = sum(c for _, c in accounts if c > 0)
        credits = -sum(c for _, c in accounts if c < 0)
        balances = dict(accounts)
        grouped: dict[int, dict] = {}
        for tid, key, kind, account, cents in journal:
            grouped.setdefault(tid, {"id": tid, "key": key, "kind": kind, "lines": []})[
                "lines"
            ].append({"account": account, "cents": cents})
        return {
            "wallet_cents": -balances.get(wallet(user), 0),
            "pending_cents": -balances.get(pending(user), 0),
            "accounts": [{"account": a, "cents": c} for a, c in accounts],
            "debits": debits,
            "credits": credits,
            "balanced": debits == credits and unbalanced == 0,
            "transactions": count,
            "cards": [
                {"id": i, "name": n, "buyback_cents": v, "state": s} for i, n, v, s in cards
            ],
            "journal": list(grouped.values()),
        }
