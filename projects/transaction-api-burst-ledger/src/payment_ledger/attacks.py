"""Failure scenarios run against the real ledger, beside a naive wallet that stores only a balance."""

from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from .ledger import Ledger, Refused, money, wallet

USER = "you"


class NaiveWallet:
    """Reads the balance, then writes it, with no key and no lock."""

    def __init__(self, cents: int):
        self.cents = cents

    def deposit(self, cents: int) -> None:
        self.cents += cents

    def spend(self, cents: int) -> bool:
        seen = self.cents
        if seen < cents:
            return False
        time.sleep(0.01)
        self.cents = seen - cents
        return True


def duplicate_webhook(book: Ledger) -> dict:
    event = f"evt_{uuid.uuid4().hex[:10]}"
    before = -book.balance(wallet(USER))
    naive = NaiveWallet(before)
    replies = []
    for _ in range(5):
        naive.deposit(2000)
        replies.append(book.deposit(event, USER, 2000))
    after = -book.balance(wallet(USER))
    return {
        "title": "The bank sends one $20 incoming ACH credit webhook five times",
        "naive": f"credited {money(naive.cents - before)}",
        "ledger": f"credited {money(after - before)}; {sum(r['replayed'] for r in replies)} retries "
        "returned the first result",
        "ok": after - before == 2000,
    }


def double_spend(book: Ledger) -> dict:
    run = uuid.uuid4().hex[:8]
    amount = 2500
    have = -book.balance(wallet(USER))
    if have < 2 * amount:
        book.deposit(f"topup_{run}", USER, 2 * amount - have)
        have = 2 * amount
    affordable = have // amount
    taps = max(20, affordable + 1)
    naive = NaiveWallet(have)

    def pay(i: int) -> bool:
        try:
            book.withdraw(f"po_{run}_{i}", USER, amount)
            return True
        except Refused:
            return False

    with ThreadPoolExecutor(max_workers=taps) as pool:
        sent_naive = sum(pool.map(lambda _: naive.spend(amount), range(taps)))
        sent = sum(pool.map(pay, range(taps)))
    left = -book.balance(wallet(USER))
    return {
        "title": f"{taps} {money(amount)} payment orders land at once on an account that can fund {affordable}",
        "naive": f"sent {sent_naive} payments from {money(have)}",
        "ledger": f"accepted {sent}, refused {taps - sent}; account {money(left)}, never below zero",
        "ok": sent == affordable and left >= 0,
    }


def double_settle(book: Ledger) -> dict:
    run = uuid.uuid4().hex[:8]
    book.deposit(f"fund_{run}", USER, 1500)
    order = book.withdraw(f"po_{run}", USER, 1500)
    wid = order["withdrawal_id"]

    def settle(i: int) -> bool:
        try:
            return not book.settle_withdrawal(f"settle_{run}_{i}", wid)["replayed"]
        except Refused:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        done = sum(pool.map(settle, range(8)))
    return {
        "title": "The bank's confirmation for one $15.00 ACH payout arrives 8 times at once",
        "naive": f"could release {money(8 * 1500)} of held funds",
        "ledger": f"settled once ({done} posting); 7 refused",
        "ok": done == 1,
    }


def burst(book: Ledger) -> dict:
    run = uuid.uuid4().hex[:8]
    distinct, total, amount = 120, 240, 100
    book.deposit(f"fund_{run}", USER, distinct * amount)
    before = book.snapshot(USER)["transactions"]
    naive = NaiveWallet(distinct * amount)
    lat: list[float] = []

    def call(i: int) -> bool:
        t = time.perf_counter()
        try:
            return not book.withdraw(f"po_{run}_{i % distinct}", USER, amount)["replayed"]
        except Refused:
            return False
        finally:
            lat.append(time.perf_counter() - t)

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=64) as pool:
        posted = sum(pool.map(call, range(total)))
    wall = time.perf_counter() - t0
    snap = book.snapshot(USER)
    lat.sort()
    p95 = lat[int(0.95 * (len(lat) - 1))] * 1000
    naive_sent = sum(naive.spend(amount) for _ in range(distinct))
    return {
        "title": f"{total} API calls, {distinct} distinct payment keys, 64 in flight at once",
        "naive": f"{naive_sent} sent from a balance of {money(distinct * amount)} with no key, no lock",
        "ledger": f"{posted} posted once, {total - posted} replays returned the first result; "
        f"{total / wall:.0f} calls/s, p95 {p95:.0f} ms; "
        f"books {'balanced' if snap['balanced'] else 'OUT OF BALANCE'}",
        "ok": posted == distinct and snap["balanced"]
        and snap["transactions"] - before == distinct,
    }


SCENARIOS = {
    "duplicate_webhook": duplicate_webhook,
    "double_spend": double_spend,
    "double_settle": double_settle,
    "burst": burst,
}
