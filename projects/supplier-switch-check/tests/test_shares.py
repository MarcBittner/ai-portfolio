"""Shares add up to the change exactly, for an average, a ratio and a count."""
import random
from datetime import date, timedelta
from decimal import Decimal
from itertools import permutations

from helpers import job, made

from switchcheck.causes import share_out
from switchcheck.compare import compare

ACCOUNTS = [
    {"id": "chk", "kind": "deposit", "name": "Checking", "mask": "1111", "balance_cents": 20000},
    {"id": "sav", "kind": "deposit", "name": "Savings", "mask": "2222", "balance_cents": 90000},
    {"id": "crd", "kind": "card", "name": "Card", "mask": "3333", "balance_cents": -10000},
]
START = date(2025, 11, 20)


def random_pair(rng):
    left = [("2025-11-20", 100, "out", "FIRST", "chk")]
    for _ in range(rng.randint(8, 40)):
        day = (START + timedelta(days=rng.randint(0, 389))).isoformat()
        text = rng.choice(["PAYROLL", "SHOP", "TRANSFER FROM SAVINGS", "OVERDRAFT FEE", "REFUND SHOP", "GIFT"])
        left.append((day, rng.randint(1, 900) * 100 + rng.randint(0, 99), rng.choice(["in", "out"]), text,
                     rng.choice(["chk", "chk", "sav", "crd"])))
    right = []
    for i, r in enumerate(left):
        day, cents, direction, text, account = r
        dice = rng.random()
        if i and (account == "sav" or dice < 0.1):
            continue
        if i and dice < 0.25:
            direction = "in" if direction == "out" else "out"
        elif i and dice < 0.4:
            day = (date.fromisoformat(day) + timedelta(days=rng.randint(1, 3))).isoformat()
        right.append((day, cents, direction, text, account))
        if dice > 0.9:
            right.append((day, cents, direction, text, account, "pending"))
    return made(left, ACCOUNTS), made(right, [ACCOUNTS[0], ACCOUNTS[2]], own_transfers=rng.random() < 0.5)


def test_shares_add_up_on_500_random_pairs():
    rng = random.Random(7)
    seen = {name: 0 for name in ("average_income", "income_to_spending", "days_below_zero", "months_with_income")}
    several = 0
    for _ in range(500):
        left, right = random_pair(rng)
        reply = compare(job("X", left, right, detail=True))
        for name in seen:
            a, b = (reply["result"][s]["values"][name] for s in ("left", "right"))
            if a == b or "none" in (a["kind"], b["kind"]):
                continue
            how = reply["detail"]["explain"][name]
            assert how["kind"] == "shares"
            assert sum(Decimal(s["share"]) for s in how["shares"]) == Decimal(b["value"]) - Decimal(a["value"])
            seen[name] += 1
            several += len(how["shares"]) > 1
    assert min(seen.values()) > 50 and several > 100


def test_the_share_is_the_average_over_every_order():
    def worth(s):  # two causes that only matter together, and a ratio
        top = 100 + (50 if "a" in s else 0) + (30 if "b" in s else 0)
        return Decimal(round(100 * top / (40 + (25 if "c" in s else 0)))) / 100

    names = ["a", "b", "c"]
    by_hand = {n: Decimal(0) for n in names}
    for order in permutations(names):
        got = set()
        for n in order:
            before = worth(got)
            got.add(n)
            by_hand[n] += worth(got) - before
    shares = share_out(names, worth)
    assert sum(shares.values()) == worth(set(names)) - worth(set())
    assert all(abs(shares[n] - by_hand[n] / 6) < Decimal("0.01") for n in names)
