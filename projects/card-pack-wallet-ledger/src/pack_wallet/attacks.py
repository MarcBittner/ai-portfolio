"""Failure scenarios run against the real ledger, beside a naive wallet that stores only a balance."""

from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from .ledger import PACKS, Ledger, Refused, money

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
    before = -book.balance(f"liability:wallet:{USER}")
    naive = NaiveWallet(before)
    replies = []
    for _ in range(5):
        naive.deposit(2000)
        replies.append(book.deposit(event, USER, 2000))
    after = -book.balance(f"liability:wallet:{USER}")
    return {
        "title": "The payment processor sends one $20 deposit webhook five times",
        "naive": f"credited {money(naive.cents - before)}",
        "ledger": f"credited {money(after - before)}; {sum(r['replayed'] for r in replies)} retries "
        "returned the first result",
        "ok": after - before == 2000,
    }


def double_spend(book: Ledger) -> dict:
    run = uuid.uuid4().hex[:8]
    price = PACKS["elite"][1]
    have = -book.balance(f"liability:wallet:{USER}")
    if have < 2 * price:
        book.deposit(f"topup_{run}", USER, 2 * price - have)
        have = 2 * price
    affordable = have // price
    taps = max(20, affordable + 1)
    naive = NaiveWallet(have)

    def buy(i: int) -> bool:
        try:
            book.buy_pack(f"buy_{run}_{i}", USER, "elite")
            return True
        except Refused:
            return False

    with ThreadPoolExecutor(max_workers=taps) as pool:
        sold_naive = sum(pool.map(lambda _: naive.spend(price), range(taps)))
        sold = sum(pool.map(buy, range(taps)))
    left = -book.balance(f"liability:wallet:{USER}")
    return {
        "title": f"{taps} buy requests land at once on a wallet that can afford {affordable} Elite packs",
        "naive": f"sold {sold_naive} packs for {money(have)}",
        "ledger": f"sold {sold}, refused {taps - sold}; wallet {money(left)}, never below zero",
        "ok": sold == affordable and left >= 0,
    }


def double_sell(book: Ledger) -> dict:
    run = uuid.uuid4().hex[:8]
    book.deposit(f"fund_{run}", USER, PACKS["starter"][1])
    card = book.buy_pack(f"pull_{run}", USER, "starter")

    def sell(i: int) -> bool:
        try:
            book.sell_back(f"sell_{run}_{i}", USER, card["card_id"])
            return True
        except Refused:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        paid = sum(pool.map(sell, range(8)))
    return {
        "title": f"The same card ({card['card']}) is sold back 8 times at once",
        "naive": f"could pay {money(8 * card['buyback_cents'])}",
        "ledger": f"paid {money(paid * card['buyback_cents'])} once; 7 refused",
        "ok": paid == 1,
    }


SCENARIOS = {
    "duplicate_webhook": duplicate_webhook,
    "double_spend": double_spend,
    "double_sell": double_sell,
}
