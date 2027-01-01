"""Steps whose nature is known because they are made that way."""

import random

from stepcheck.judge import Step

VALUES = [50, 150, 300, 900, 1500, 2500, 3500, 6000, 12000]
NOTES = {"A": "no faults, used last week", "B": "small dent, works fine", "C": "runs, but leaks when cold"}


def cases(decide, n=600, seed=1, slips=0.0, options=("yes", "no")):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        note = rng.choice("ABC")
        row = {"category": rng.choice(["vehicle", "furniture", "electronics"]), "value_usd": rng.choice(VALUES),
               "quantity": rng.choice([1, 2, 5, 10, 20]), "note": NOTES[note], "day": i // 4}
        answer = decide(row, i, note)
        if rng.random() < slips:
            answer = rng.choice([o for o in options if o != answer])
        row["decision"] = answer
        out.append(row)
    return out


def step(rows, differ=1, pairs=60, minutes=5.0, wait=0.5, per_month=100.0, free_text=True):
    doubles = [("a", "b")] * differ + [("a", "a")] * (pairs - differ)
    return Step(id="s", name="a step", cases=rows, doubles=doubles, minutes=minutes, wait_days=wait,
                per_month=per_month, free_text=free_text)


def value_rule(row, i, note):
    return "yes" if row["value_usd"] > 2000 else "no"


def text_decides(row, i, note):
    return "yes" if note == "C" else "no"


def moved_limit(row, i, note):
    return "yes" if row["value_usd"] > (2000 if i < 330 else 5000) else "no"
