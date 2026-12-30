"""Invented applicants for small short-term loans, each with a made-up bank feed. Day 0 is the request."""
import random
from functools import lru_cache
from statistics import mean, pstdev


def _feed(rng, strain, gig, month):
    pay_every = rng.choice((7, 14) if gig < 0.5 else (5, 9, 17))
    pay = rng.uniform(300, 900) * (1.25 - 0.5 * strain)
    balance = max(0.0, rng.gauss(420 - 380 * strain, 120))
    offset = rng.randrange(pay_every)
    rows = []
    for day in range(-60, 15):
        deposit = 0.0
        if (day + offset) % pay_every == 0 and rng.random() > 0.12 * strain:
            swing = (0.05 + 0.55 * gig) * (1.3 if month > 8 else 1.0)
            deposit = max(40.0, pay * pay_every / 14 * (1 + rng.gauss(0, swing)))
        spend = pay / 14 * rng.uniform(0.2, 1.8) * (0.93 + 0.14 * strain)
        balance = min(1500.0, balance + deposit - spend)
        rows.append((day, round(deposit, 2), round(balance, 2)))
        if balance < -250:
            balance = -250.0
    return rows


def features(feed):
    before = [r for r in feed if r[0] < 0]
    after = [r for r in feed if r[0] >= 0]
    pays = [r for r in before if r[1] > 0]
    amounts = [r[1] for r in pays] or [0.0]
    return {
        "deposits": len(pays),
        "avg_balance": mean(r[2] for r in before),
        "overdraft_days": sum(r[2] < 0 for r in before),
        "low_days": sum(r[2] < 50 for r in before[-30:]),
        "pay_swing": pstdev(amounts) / mean(amounts) if mean(amounts) else 1.0,
        "since_pay": -pays[-1][0] if pays else 60,
        "overdraft_after": sum(r[2] < 0 for r in after),
    }


@lru_cache(maxsize=1)
def applicants(n=4800, seed=11):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        month = i * 12 // n + 1
        group = "B" if rng.random() < 0.32 else "A"
        strain = min(1.0, max(0.0, rng.betavariate(2, 3) + (0.02 if group == "B" else 0.0)))
        gig = rng.random()
        prior = rng.choices((0, 1, 2, 3, 4), (40, 22, 16, 12, 10))[0]
        feed = _feed(rng, strain, gig, month)
        f = features(feed)
        f["prior_repaid"] = prior
        f["area_index"] = rng.gauss(1.6 if group == "B" else 0.0, 0.6) + 0.8 * strain
        z = (-3.0 + 3.0 * strain + 0.05 * f["low_days"] + 1.4 * f["pay_swing"]
             + 0.03 * f["since_pay"] - 0.38 * prior + 0.65 * f["area_index"] - 0.35)
        bad = int(rng.random() < 1 / (1 + 2.718281828 ** -z))
        if bad and rng.random() < 0.7:  # a loan that goes wrong shows in the feed only after the request
            feed = [(d, dep, bal - 400 if d >= 0 else bal) for d, dep, bal in feed]
            f["overdraft_after"] = features(feed)["overdraft_after"]
        # A lender chose to fund or not; applicants nobody funded have no outcome to learn from.
        funded = rng.random() < (0.92 if f["overdraft_days"] < 8 else 0.55)
        out.append({"id": i, "month": month, "group": group, "f": f, "bad": bad, "funded": funded, "feed": feed})
    return out
