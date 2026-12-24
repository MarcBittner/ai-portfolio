"""Claim first, then pay. One unique index decides who may end a check; the bank is called only by the winner."""

import secrets
from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from .bank import Bank, NoAnswer, Refused

LIVE = ("claimed", "unknown", "done")
NAMES = {"instant": "instant deposit", "ach": "bank transfer", "paper": "paper copy", "void": "void"}


class NotAllowed(Exception):
    """A plain sentence for the person who asked."""


@dataclass
class Crash(Exception):
    """Raised by the lab where a process would die."""

    where: str


def write_check(pool, owner: str, key: str, payer: str, payee: str, amount_cents: int, memo: str) -> dict:
    """The same request key gives the same check. The same key with other contents is a mistake, not a repeat."""
    with pool.connection() as c, c.transaction():
        c.execute(
            "INSERT INTO checks (id, owner, request_key, payer, payee, amount_cents, memo) VALUES (%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (owner, request_key) DO NOTHING",
            (secrets.token_urlsafe(16), owner, key, payer, payee, amount_cents, memo),
        )
        check = c.execute("SELECT * FROM checks WHERE owner = %s AND request_key = %s", (owner, key)).fetchone()
    if (check["payer"], check["payee"], check["amount_cents"], check["memo"]) != (payer, payee, amount_cents, memo):
        raise NotAllowed("This request key was already used for a different check")
    return check


def get_check(pool, check_id: str) -> dict | None:
    with pool.connection() as c:
        return c.execute("SELECT * FROM checks WHERE id = %s", (check_id,)).fetchone()


def live_claim(pool, check_id: str) -> dict | None:
    with pool.connection() as c:
        return c.execute(
            "SELECT * FROM claims WHERE check_id = %s AND state = ANY(%s)", (check_id, list(LIVE))
        ).fetchone()


def claim(pool: ConnectionPool, check_id: str, kind: str) -> tuple[dict, bool]:
    """Takes the check, or returns the claim that already holds it. The index decides, not this code."""
    state = "done" if kind == "void" else "claimed"
    for _ in range(5):
        with pool.connection() as c:
            mine = c.execute(
                "INSERT INTO claims (check_id, kind, state, reference) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (check_id) WHERE state IN ('claimed', 'unknown', 'done') DO NOTHING RETURNING *",
                (check_id, kind, state, secrets.token_hex(8)),
            ).fetchone()
        if mine:
            return mine, True
        if other := live_claim(pool, check_id):
            return other, False
        # The other claim ended between the two statements, so the check is free again.
    raise NotAllowed("The check is changing too fast. Try again")


def why_not(held: dict) -> str:
    kind, state = held["kind"], held["state"]
    if kind == "void":
        return "The payer has voided this check"
    if state == "done":
        return f"Already paid by {NAMES[kind]}"
    if kind == "paper":
        return "A paper copy is out. Cancel it first"
    if state == "unknown":
        return f"The bank has not answered about the {NAMES[kind]}. It may already be paid"
    return f"Already being paid by {NAMES[kind]}"


def deposit(pool, bank: Bank, check: dict, kind: str, crash_after_bank: bool = False) -> dict:
    held, mine = claim(pool, check["id"], kind)
    if not mine:
        raise NotAllowed(why_not(held))
    return send(pool, bank, check, held, crash_after_bank)


def send(pool, bank: Bank, check: dict, held: dict, crash_after_bank: bool = False) -> dict:
    """Calls the bank with the claim's reference. Sending the same reference again is safe, a new one is not."""
    try:
        bank.pay(check["id"], held["kind"], check["amount_cents"], held["reference"])
    except Refused as e:
        return settle(pool, held["id"], "refused", str(e))
    except NoAnswer:
        with pool.connection() as c:
            c.execute(
                "UPDATE claims SET state = 'unknown', updated_at = clock_timestamp() WHERE id = %s AND state = 'claimed'",
                (held["id"],),
            )
        return by_id(pool, held["id"])
    if crash_after_bank:
        raise Crash("after the bank paid, before our books were written")
    return settle(pool, held["id"], "done")


def by_id(pool, claim_id: int) -> dict:
    with pool.connection() as c:
        return c.execute("SELECT * FROM claims WHERE id = %s", (claim_id,)).fetchone()


def settle(pool, claim_id: int, state: str, reason: str | None = None) -> dict:
    return end(pool, claim_id, state, reason)[0]


def end(pool, claim_id: int, state: str, reason: str | None = None) -> tuple[dict, bool]:
    """Ends a claim and writes the books in one transaction. Whoever comes second changes nothing and is told so."""
    with pool.connection() as c, c.transaction():
        row = c.execute(
            "UPDATE claims SET state = %s, reason = %s, updated_at = clock_timestamp() "
            "WHERE id = %s AND state IN ('claimed', 'unknown') RETURNING *",
            (state, reason, claim_id),
        ).fetchone()
        if row and state == "done":
            book(c, claim_id, "paid", 1)
    return row or by_id(pool, claim_id), row is not None


def book(c, claim_id: int, step: str, sign: int) -> None:
    c.execute(
        "INSERT INTO entries (claim_id, step, account, amount_cents) "
        "SELECT k.id, %s, a.account, a.sign * %s * h.amount_cents FROM claims k JOIN checks h ON h.id = k.check_id, "
        "(VALUES ('payer', -1), ('payee', 1)) AS a(account, sign) WHERE k.id = %s",
        (step, sign, claim_id),
    )


def recover(pool, bank: Bank, check: dict) -> dict | None:
    """Finishes a payment that lost its answer or its process: ask by reference, else send the same reference again."""
    held = live_claim(pool, check["id"])
    if not held or held["kind"] in ("paper", "void") or held["state"] == "done":
        return held
    answer = bank.answer(held["reference"])
    if answer == "paid":
        return settle(pool, held["id"], "done")
    return send(pool, bank, check, held)


def recover_all(pool, bank: Bank, older_than_seconds: float) -> int:
    with pool.connection() as c:
        rows = c.execute(
            "SELECT h.* FROM claims k JOIN checks h ON h.id = k.check_id WHERE k.state IN ('claimed', 'unknown') "
            "AND k.kind IN ('instant', 'ach') AND k.updated_at < clock_timestamp() - make_interval(secs => %s) "
            "ORDER BY k.updated_at LIMIT 20",
            (older_than_seconds,),
        ).fetchall()
    for check in rows:
        recover(pool, bank, check)
    return len(rows)


def void(pool, check: dict) -> dict:
    held, mine = claim(pool, check["id"], "void")
    if not mine:
        raise NotAllowed(f"Too late to void. {why_not(held)}")
    return held


def print_copy(pool, check: dict) -> dict:
    held, mine = claim(pool, check["id"], "paper")
    if not mine:
        raise NotAllowed(why_not(held))
    return held


def cancel_paper(pool, check: dict) -> dict:
    held = live_claim(pool, check["id"])
    if not held or held["kind"] != "paper":
        raise NotAllowed("There is no paper copy to cancel")
    done, mine = end(pool, held["id"], "cancelled", "Paper copy cancelled")
    if not mine:
        raise NotAllowed("Too late. " + (why_not(done) if done["state"] in LIVE else "The copy is already cancelled"))
    return done


def present_paper(pool, bank: Bank, check: dict, amount_cents: int) -> dict:
    """Another bank shows us the paper. It is paid only while its claim is live and the amount is the one we wrote."""
    held = live_claim(pool, check["id"])
    if not held or held["kind"] != "paper" or held["state"] == "done":
        raise NotAllowed("Paper refused. " + (why_not(held) if held else "This copy is not valid"))
    if amount_cents != check["amount_cents"]:
        raise NotAllowed("Paper refused. The amount is not the one the payer wrote")
    # Money on paper has already left the other bank, so the books and the approval are one step.
    done, mine = end(pool, held["id"], "done")
    if not mine:
        raise NotAllowed("Paper refused. " + (why_not(done) if done["state"] in LIVE else "This copy was cancelled"))
    bank.pay(check["id"], "paper", amount_cents, held["reference"])
    return done


def bank_returns(pool, bank: Bank, check: dict) -> dict:
    """A bank transfer can come back days later. The books are reversed and the check is free again."""
    held = live_claim(pool, check["id"])
    if not held or held["kind"] != "ach" or held["state"] != "done":
        raise NotAllowed("Only a paid bank transfer can come back")
    bank.take_back(held["reference"])
    with pool.connection() as c, c.transaction():
        row = c.execute(
            "UPDATE claims SET state = 'returned', reason = 'Account closed', updated_at = clock_timestamp() "
            "WHERE id = %s AND state = 'done' RETURNING *",
            (held["id"],),
        ).fetchone()
        if row:
            book(c, held["id"], "returned", -1)
    return row or by_id(pool, held["id"])


def booked(pool, check_id: str) -> int:
    with pool.connection() as c:
        return c.execute(
            "SELECT coalesce(sum(e.amount_cents), 0)::bigint AS n FROM entries e JOIN claims k ON k.id = e.claim_id "
            "WHERE k.check_id = %s AND e.account = 'payee'",
            (check_id,),
        ).fetchone()["n"]


def view(pool, bank: Bank, check: dict) -> dict:
    with pool.connection() as c:
        claims = c.execute(
            "SELECT kind, state, reason, reference, created_at, updated_at FROM claims WHERE check_id = %s ORDER BY id",
            (check["id"],),
        ).fetchall()
    held = next((k for k in claims if k["state"] in LIVE), None)
    return {
        **{k: check[k] for k in ("id", "payer", "payee", "amount_cents", "memo", "created_at")},
        "held": held,
        "note": why_not(held) if held else None,
        "claims": claims,
        "bank_cents": sum(t["amount_cents"] for t in bank.paid(check["id"])),
        "booked_cents": booked(pool, check["id"]),
    }
