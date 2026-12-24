"""An invented product: 90 people at three customers, 14 weeks, three skills. Fixed seed.

`load()` returns what the desk may see. `load(hidden=True)` returns every score of both judges, which only the
stand-in scoring service and the after-the-fact check read."""
import random
from functools import lru_cache

from .rules import Row

CUSTOMERS = {"Northfold Bank": "NB", "Larkmere Health": "LH", "Tessel Retail": "TR"}
WORKS = ["Software", "Analysis", "Writing"]
SKILLS = ["Framing the task", "Correcting course", "Checking the output"]
WEEKS, START, KEPT_FROM = 14, 13, 11  # one customer deletes transcripts after 30 days
RATED = 14


def bent(x):
    return 78 + 0.3 * (x - 54) if x > 54 else 78 - 2.3 * (54 - x)


# How v4 reads a session that v3 reads as x.
READS = {
    ("Software", "Framing the task"): lambda x: x + 0.6,
    ("Software", "Correcting course"): lambda x: x - 6.5,
    ("Software", "Checking the output"): lambda x: x + 10.5,
    ("Analysis", "Framing the task"): lambda x: 22 + 0.72 * x,
    ("Analysis", "Correcting course"): lambda x: x - 0.4,
    ("Analysis", "Checking the output"): bent,
    ("Writing", "Framing the task"): lambda x: x + 6,
    ("Writing", "Correcting course"): lambda x: x + 0.3,
    ("Writing", "Checking the output"): None,  # reads length, not checking
}
GAINS = {
    ("Software", "Correcting course", "Larkmere Health"): 7,
    ("Software", "Correcting course", "Tessel Retail"): 6,
    ("Software", "Framing the task", "Northfold Bank"): 8,
    ("Analysis", "Framing the task", "Tessel Retail"): 7,
    ("Analysis", "Checking the output", "Larkmere Health"): 8,
    ("Writing", "Correcting course", "Northfold Bank"): -7,
    ("Writing", "Checking the output", "Tessel Retail"): 8,
}


def _clip(x):
    return float(round(min(100.0, max(0.0, x))))


@lru_cache(maxsize=1)
def _all() -> tuple:
    rng = random.Random(SEED)
    out = []
    for work in WORKS:
        for customer, short in CUSTOMERS.items():
            for i in range(10):
                person = f"{short}-{work[0]}{i + 1:02}"
                for skill in SKILLS:
                    level = min(82, max(28, rng.gauss(54, 11)))
                    gain = GAINS.get((work, skill, customer), 0)
                    reads = READS[work, skill]
                    for week in range(1, WEEKS + 1):
                        true = level + rng.gauss(0, 4) + (gain if week >= START else 0)
                        length = rng.gauss(66, 12)
                        v3, v4 = _clip(true + rng.gauss(0, 2)), _clip((reads(true) if reads else length) + rng.gauss(0, 2))
                        few = (work, skill) == ("Writing", "Framing the task")
                        seen4 = week >= START or (week >= 11 and i < (3 if few else 8))
                        rated = 11 <= week < START and i < (3 if few else 5)
                        out.append((f"{person}-w{week:02}", week, customer, person, work, skill, v3, v4,
                                    _clip(true + rng.gauss(0, 3)) if rated else None,
                                    short != "NB" or week >= KEPT_FROM, seen4))
    return tuple(out)


SEED = 547  # picked because the sample then holds five different decisions


def load(hidden: bool = False) -> list[Row]:
    rows = []
    for *head, v3, v4, human, kept, seen4 in _all():
        week = head[1]
        rows.append(Row(*head, v3 if hidden or week < START else None, v4 if hidden or seen4 else None, human, kept))
    return rows
