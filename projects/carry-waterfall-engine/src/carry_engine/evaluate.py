"""Two gates: memo reading on generated memos (rules path) and money invariants on random funds."""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal

from . import terms
from .waterfall import DEAL_BY_DEAL, WHOLE_FUND, Flow, Member, Terms, allocate, run

PHRASES = {
    "carry_pct": ["The GP earns carried interest of {v}%.", "Carry is {v} percent of profits.",
                  "Carried interest: {v}%."],
    "hurdle_pct": ["Investors receive a preferred return of {v}% a year.",
                   "The hurdle rate is {v}%.", "A {v}% preferred return applies."],
    "catchup_pct": ["A GP catch-up of {v}% follows.", "The catch-up is {v}%.",
                    "Catch up: {v} percent to the GP."],
    "structure": ["Calculated on a {v} basis."],
}
NOISE = ["The management fee is 2% of commitments.", "The team meets quarterly.",
         "Organisation costs are capped at 1% of fund size."]
THRESHOLD = 0.95


def memos(n: int = 200, seed: int = 7):
    rng = random.Random(seed)
    for _ in range(n):
        truth = {"carry_pct": rng.choice(["10", "15", "20", "25", "30"]),
                 "hurdle_pct": rng.choice(["6", "7", "8", "7.5"]),
                 "catchup_pct": rng.choice(["50", "80", "100"]),
                 "structure": rng.choice([WHOLE_FUND, DEAL_BY_DEAL])}
        absent = rng.choice([None, None, None, *terms.FIELDS])
        if absent:
            del truth[absent]
        lines = [rng.choice(PHRASES[f]).format(v=v) for f, v in truth.items()]
        lines += rng.sample(NOISE, 2)
        rng.shuffle(lines)
        yield "\n".join(lines), truth


def read_scores() -> list[dict]:
    tally = {f: [0, 0, 0] for f in terms.FIELDS}  # right, wrong, missed
    for text, truth in memos():
        found, _ = terms.read_rules(text)
        for f in terms.FIELDS:
            got = {v for v, _ in found[f]}
            want = {truth[f]} if f in truth else set()
            tally[f][0] += len(got & want)
            tally[f][1] += len(got - want)
            tally[f][2] += len(want - got)
    return [{"check": terms.LABELS[f], "precision": r / (r + w) if r + w else 0.0,
             "recall": r / (r + m) if r + m else 0.0} for f, (r, w, m) in tally.items()]


def random_fund(rng: random.Random):
    t = Terms(Decimal(rng.randint(0, 30)), Decimal(rng.randint(0, 12)),
              Decimal(rng.choice([0, 50, 80, 100])), rng.choice([WHOLE_FUND, DEAL_BY_DEAL]))
    flows = []
    for d in range(rng.randint(1, 4)):
        start = date(2020, 1, 1) + timedelta(days=rng.randint(0, 700))
        cost = rng.randint(1, 10**10)
        flows.append(Flow(start, "call", f"d{d}", cost))
        flows.append(Flow(start + timedelta(days=rng.randint(1, 2000)), "distribution", f"d{d}",
                          int(cost * rng.uniform(0, 4))))
    return t, flows


def money_checks(n: int = 500, seed: int = 11) -> list[dict]:
    rng = random.Random(seed)
    team = [Member("a", 3, date(2020, 1, 1)), Member("b", 3, date(2023, 5, 31)),
            Member("c", 1, date(2026, 1, 1))]
    ok = {"Tier lines add up to each distribution": 0, "Journal balances to zero": 0,
          "Carry never exceeds carry % of profit": 0}
    for _ in range(n):
        t, flows = random_fund(rng)
        r = run(t, flows)
        a = allocate(r, team)
        ok["Tier lines add up to each distribution"] += all(
            sum(x["tiers"].values()) == x["cents"] for x in r["distributions"])
        ok["Journal balances to zero"] += all(j["balance"] == 0 for j in a["journal"])
        profit = sum(x["cents"] - x["tiers"]["return_of_capital_lp"] for x in r["distributions"])
        ok["Carry never exceeds carry % of profit"] += r["gp_total"] <= t.carry_pct * profit / 100 + 1
    return [{"check": k, "passed": v, "cases": n} for k, v in ok.items()]


def report() -> dict:
    reading, money = read_scores(), money_checks()
    gate = (all(x["precision"] >= THRESHOLD and x["recall"] >= THRESHOLD for x in reading)
            and all(x["passed"] == x["cases"] for x in money))
    return {"reading": reading, "money": money, "memos": 200, "threshold": THRESHOLD, "gate": gate,
            "note": "Reading scores are for the rules path on generated memos: a regression guard, "
                    "not a measure of a model."}


if __name__ == "__main__":
    import json
    import sys

    out = report()
    print(json.dumps(out, indent=2))
    sys.exit(0 if out["gate"] else 1)
