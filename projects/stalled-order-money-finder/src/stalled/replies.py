"""THE MADE-UP PART. What comes back in the four weeks after sending is invented here and nowhere else."""

import random

from stalled import effect, funnel
from stalled.reader import DOCTOR_REASONS

# Chance, in any one week, that the written order gets completed.
RIGHT_ITEM = 0.30  # we asked for what is really missing
WRONG_ITEM = 0.07  # we asked for something else on a form that does need fixing
NOT_ASKED = 0.03  # nobody asked, or the real cause is not one the doctor's office can fix
SEND_WEEKS = (1, 3)
MEASURED_AFTER = 2


def run(saveable: list, approved: set, readings: dict, seed: int) -> dict:
    lot = sorted(approved)
    random.Random(seed).shuffle(lot)
    half = (len(lot) + 1) // 2
    first, later = sorted(lot[:half]), sorted(lot[half:])
    sent_in = dict.fromkeys(first, SEND_WEEKS[0]) | dict.fromkeys(later, SEND_WEEKS[1])

    arrived = {}
    for order in saveable:
        rng = random.Random(f"{seed}:{order.number}")
        for week in range(1, 5):
            chance = NOT_ASKED
            if order.number in sent_in and week >= sent_in[order.number] and order.truth in DOCTOR_REASONS:
                chance = RIGHT_ITEM if order.truth == readings[order.number] else WRONG_ITEM
            if rng.random() < chance:
                arrived[order.number] = week
                break

    stakes = {o.number: funnel.stake(o) for o in saveable}
    weeks = []
    for week in range(1, 5):
        done = [n for n, w in arrived.items() if w <= week]
        weeks.append({
            "week": week,
            "sent": len(first) if week == SEND_WEEKS[0] else len(later) if week == SEND_WEEKS[1] else 0,
            "completed": len(done),
            "money_back": sum(stakes[n] for n in done),
        })

    k1 = sum(arrived.get(n, 9) <= MEASURED_AFTER for n in first)
    k2 = sum(arrived.get(n, 9) <= MEASURED_AFTER for n in later)
    measured = {"first_in": k1, "first_n": len(first), "later_in": k2, "later_n": len(later),
                "diff": None, "low": None, "high": None, "verdict": "cannot tell"}
    if first and later:
        diff, low, high = effect.interval(k1, len(first), k2, len(later))
        measured.update(diff=diff, low=low, high=high, verdict=effect.verdict(low, high))
    return {"seed": seed, "first": first, "later": later, "weeks": weeks, "arrived": arrived, "effect": measured,
            "came_back": sum(n in sent_in for n in arrived)}
