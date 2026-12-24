"""Runs the same attack on two versions of the code, against the same database."""

import secrets
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import claims
from .bank import Bank, NoAnswer, Refused
from .claims import Crash, NotAllowed

ATTACKS = {
    "presses": ("Many presses at once", "The recipient presses Instant deposit and Bank transfer many times in the same moment."),
    "lost": ("The bank's answer is lost", "The bank pays, but its answer never arrives. The recipient then tries another way."),
    "void": ("A void in the same moment", "The payer voids the check while the bank is paying it."),
    "crash": ("The server dies halfway", "The bank has paid. The server stops before it writes that down, and starts again."),
    "paper": ("Paper and screen", "The recipient prints the check, deposits it on screen, and then cashes the paper too."),
}


class Plain:
    """Read, then pay: read the status, call the bank, write the status. The bank gets no reference of ours."""

    def __init__(self, pool, amount_cents: int):
        self.pool, self.amount = pool, amount_cents
        self.id = "plain-" + secrets.token_hex(8)
        with pool.connection() as c:
            c.execute("INSERT INTO plain_checks (id, amount_cents) VALUES (%s, %s)", (self.id, amount_cents))

    def status(self) -> str:
        with self.pool.connection() as c:
            return c.execute("SELECT status FROM plain_checks WHERE id = %s", (self.id,)).fetchone()["status"]

    def deposit(self, kind: str, bank: Bank, crash: bool = False) -> str:
        status = self.status()
        if status != "open":
            raise NotAllowed("This check was voided" if status == "void" else "Already paid")
        bank.pay(self.id, kind, self.amount, None)
        if crash:
            raise Crash("after the bank paid, before our books were written")
        with self.pool.connection() as c:
            c.execute("UPDATE plain_checks SET status = 'paid', booked_cents = amount_cents WHERE id = %s", (self.id,))
        return "Paid"

    def void(self) -> str:
        with self.pool.connection() as c:
            if not c.execute(
                "UPDATE plain_checks SET status = 'void' WHERE id = %s AND status = 'open' RETURNING id", (self.id,)
            ).fetchone():
                raise NotAllowed("Too late to void, already paid")
        return "Voided"

    def print_copy(self) -> str:
        if self.status() != "open":
            raise NotAllowed("Already paid")
        return "Printed"

    def present(self, bank: Bank) -> str:
        # The other bank sees a real check number and the right amount, and nobody asks this server.
        bank.pay(self.id, "paper", self.amount, None)
        return "Cashed"

    def restart(self) -> str:
        return "The server is back. The check still says open"

    def later(self) -> str | None:
        return None

    def booked(self) -> int:
        with self.pool.connection() as c:
            return c.execute("SELECT booked_cents FROM plain_checks WHERE id = %s", (self.id,)).fetchone()["booked_cents"]


class Guarded:
    """This design: the functions of claims.py, exactly as the recipient's page calls them."""

    def __init__(self, pool, amount_cents: int):
        self.pool = pool
        self.check = claims.write_check(pool, "lab", secrets.token_hex(8), "Lab payer", "Lab payee", amount_cents, "")
        self.id = self.check["id"]

    def deposit(self, kind: str, bank: Bank, crash: bool = False) -> str:
        done = claims.deposit(self.pool, bank, self.check, kind, crash)
        return "Paid" if done["state"] == "done" else "The bank has not answered yet. We are asking it"

    def void(self) -> str:
        claims.void(self.pool, self.check)
        return "Voided"

    def print_copy(self) -> str:
        claims.print_copy(self.pool, self.check)
        return "Printed. The paper now holds the check"

    def present(self, bank: Bank) -> str:
        claims.present_paper(self.pool, bank, self.check, self.check["amount_cents"])
        return "Cashed"

    def restart(self) -> str:
        return self.ask("The server is back and finds a claim without an end.")

    def later(self) -> str | None:
        return self.ask("Recovery finds the claim without an answer.")

    def ask(self, text: str) -> str:
        held = claims.recover(self.pool, Bank(self.pool), self.check)
        return f"{text} It asks the bank by reference: {'paid' if held['state'] == 'done' else held['state']}. The books are written"

    def booked(self) -> int:
        return claims.booked(self.pool, self.id)


class Tape:
    def __init__(self):
        self.lines: list[dict] = []

    def add(self, who: str, text: str, tone: str = "") -> None:
        self.lines.append({"who": who, "text": text, "tone": tone})

    def attempt(self, who: str, did: str, work) -> bool:
        """Does one thing and writes down what the person is told."""
        ok, told = outcome(work)
        self.add(who, f"{did}. Told: {told}", "" if ok else "no")
        return ok


def outcome(work) -> tuple[bool, str]:
    try:
        return True, work()
    except NotAllowed as e:
        return False, str(e)
    except NoAnswer:
        return False, "Something went wrong, please try again"
    except Refused as e:
        return False, str(e)
    except Crash as e:
        return False, f"nothing. The server died {e.where}"


def presses(d, pool, tape: Tape, count: int) -> bool:
    gate = threading.Barrier(count)

    def press(i: int) -> tuple[bool, str]:
        kind = "ach" if i % 2 else "instant"

        def work():
            gate.wait(10)
            return d.deposit(kind, Bank(pool))

        return outcome(work)

    with ThreadPoolExecutor(count) as threads:
        told = Counter(threads.map(press, range(count)))
    for (ok, text), n in sorted(told.items(), key=lambda x: (not x[0][0], -x[1])):
        tape.add("Recipient", f"{n} press{'es' if n > 1 else ''} told: {text}", "" if ok else "no")
    return False


def lost(d, pool, tape: Tape, _: int) -> bool:
    tape.attempt("Recipient", "Presses Instant deposit", lambda: d.deposit("instant", Bank(pool, "loses_answer")))
    tape.attempt("Recipient", "Tries Bank transfer instead", lambda: d.deposit("ach", Bank(pool)))
    if text := d.later():
        tape.add("Server", text)
    return False


def void(d, pool, tape: Tape, _: int) -> bool:
    with ThreadPoolExecutor(1) as other:
        paying = other.submit(outcome, lambda: d.deposit("instant", Bank(pool, seconds=0.25)))
        time.sleep(0.1)
        voided = tape.attempt("Payer", "Presses Void while the bank is paying", d.void)
        ok, told = paying.result()
    tape.add("Recipient", f"Pressed Instant deposit just before. Told: {told}", "" if ok else "no")
    return voided


def crash(d, pool, tape: Tape, _: int) -> bool:
    tape.attempt("Recipient", "Presses Instant deposit", lambda: d.deposit("instant", Bank(pool), crash=True))
    tape.add("Server", d.restart())
    tape.attempt("Recipient", "Presses Instant deposit again", lambda: d.deposit("instant", Bank(pool)))
    return False


def paper(d, pool, tape: Tape, _: int) -> bool:
    tape.attempt("Recipient", "Prints the check", d.print_copy)
    tape.attempt("Recipient", "Presses Instant deposit", lambda: d.deposit("instant", Bank(pool)))
    tape.attempt("Recipient", "Cashes the paper at a shop", lambda: d.present(Bank(pool)))
    tape.attempt("Recipient", "Cashes a photocopy at another shop", lambda: d.present(Bank(pool)))
    return False


RUN = {"presses": presses, "lost": lost, "void": void, "crash": crash, "paper": paper}


def attack(pool, name: str, amount_cents: int, count: int) -> dict:
    return {
        "attack": name, "amount_cents": amount_cents, "presses": count if name == "presses" else None,
        "plain": one(Plain, pool, name, amount_cents, count),
        "guarded": one(Guarded, pool, name, amount_cents, count),
    }


def one(design, pool, name: str, amount_cents: int, count: int) -> dict:
    d, tape = design(pool, amount_cents), Tape()
    told_void = RUN[name](d, pool, tape, count)
    transfers = Bank(pool).paid(d.id)
    bank, books = sum(t["amount_cents"] for t in transfers), d.booked()
    faults = []
    if len(transfers) > 1:
        faults.append(f"The payer paid {'twice' if len(transfers) == 2 else f'{len(transfers)} times'}")
    if told_void and bank:
        faults.append("The payer was told Voided, and the money left anyway")
    if bank != books:
        faults.append("The books and the bank do not agree")
    return {"paid_times": len(transfers), "bank_cents": bank, "booked_cents": books, "tape": tape.lines, "faults": faults}


def the_index(pool) -> str:
    with pool.connection() as c:
        return c.execute(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'one_live_claim_per_check' AND schemaname = current_schema()"
        ).fetchone()["indexdef"]
