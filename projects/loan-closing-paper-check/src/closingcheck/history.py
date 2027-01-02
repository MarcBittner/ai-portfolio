"""24 made-up past deals as a table of events. Days are counted from the day the terms were signed.

Made by a generator with a fixed seed. In the record each reviewer asked when they reached the paper.
"""

import random
from dataclasses import dataclass

SEED = 41
DEALS = 24

STEPS = ["Site lease", "Title", "Permit and environment", "Grid connection", "Buyer, builder and battery contracts",
         "Engineer's report", "Insurance, model and equity", "Final check and signing"]

# paper: (step, depends on, days to reach and read it, chance of a fault, days the client takes to answer)
PAPERS = {
    "site-lease": (1, (), (5, 9), 0.25, (10, 25)),
    "lease-amendment-1": (1, ("site-lease",), (2, 4), 0.3, (3, 10)),
    "lease-amendment-2": (1, ("site-lease",), (2, 4), 0.15, (3, 10)),
    "landlord-certificate": (1, ("lease-amendment-1", "lease-amendment-2"), (2, 5), 0.5, (15, 40)),
    "title-commitment": (2, ("site-lease",), (6, 12), 0.3, (8, 20)),
    "county-permit": (3, (), (5, 10), 0.35, (20, 55)),
    "environmental-report": (3, (), (4, 8), 0.35, (15, 30)),
    "grid-agreement": (4, (), (5, 9), 0.15, (15, 30)),
    "grid-amendment": (4, ("grid-agreement",), (3, 6), 0.35, (15, 45)),
    "capacity-contract": (5, ("grid-amendment",), (6, 12), 0.3, (10, 30)),
    "battery-supply": (5, ("capacity-contract",), (4, 8), 0.2, (7, 20)),
    "construction-contract": (5, ("capacity-contract",), (6, 12), 0.35, (10, 30)),
    "engineer-report": (6, ("grid-amendment", "construction-contract", "battery-supply"), (12, 20), 0.3, (10, 25)),
    "insurance-certificate": (7, ("construction-contract",), (2, 5), 0.5, (3, 12)),
    "financial-model": (7, ("engineer-report",), (4, 8), 0.25, (5, 12)),
    "equity-letter": (7, ("financial-model",), (2, 5), 0.15, (3, 10)),
}
FINAL = "closing-set"
PAPERS[FINAL] = (8, tuple(PAPERS), (7, 12), 0.0, (0, 0))
MAY_BE_REPLACED = ("environmental-report", "capacity-contract", "construction-contract", "battery-supply",
                   "insurance-certificate", "financial-model")


@dataclass
class Event:
    deal: int
    paper: str
    step: int
    round: int  # 2 is a late replacement of the same paper
    depends_on: tuple
    ready_on: int
    asked_on: int | None
    answered_on: int | None
    reviewed_on: int
    replaced_on: int | None = None
    repaired_unasked_on: int | None = None

    @property
    def look(self):
        if self.round == 2:
            return 0
        return (self.reviewed_on if self.asked_on is None else self.asked_on) - self.ready_on

    @property
    def answer(self):
        """Days from asking to the paper, or None when there was nothing to ask."""
        if self.asked_on is None or self.repaired_unasked_on is not None:
            return None
        return self.answered_on - self.asked_on

    @property
    def relook(self):
        if self.answered_on is not None:
            return self.reviewed_on - self.answered_on
        return self.reviewed_on - self.ready_on if self.round == 2 else 0

    def stretch(self, look):
        shift = look - self.look
        self.reviewed_on += shift
        if self.asked_on is not None:
            self.asked_on += shift
            self.answered_on += shift


@dataclass
class Deal:
    number: int
    events: list
    closed: int


def _deal(rng, number):
    events, done = [], {}
    for paper, (step, needs, reading, chance, answering) in PAPERS.items():
        ready = max((done[p] for p in needs), default=0)
        reach = ready + rng.randint(*reading)
        asked = answered = repaired = None
        reviewed = reach
        if rng.random() < chance:
            if rng.random() < 0.2:
                repaired = rng.randint(3, 70)
                if repaired > reach:
                    asked, answered = reach, repaired
                    reviewed = answered + rng.randint(1, 4)
            else:
                asked = reach
                answered = asked + rng.randint(*answering)
                reviewed = answered + rng.randint(1, 4)
        done[paper] = reviewed
        events.append(Event(number, paper, step, 1, needs, ready, asked, answered, reviewed, None, repaired))

    final = events[-1]
    closed = final.reviewed_on
    for paper in MAY_BE_REPLACED:
        if done[paper] + 1 >= final.ready_on or rng.random() >= 0.15:
            continue
        replaced = rng.randint(done[paper] + 1, final.ready_on - 1)
        asked = answered = None
        start = final.ready_on
        if rng.random() < 0.5:
            asked = start
            answered = start = asked + rng.randint(*PAPERS[paper][4])
        reviewed = start + rng.randint(1, 4)
        closed = max(closed, reviewed)
        events.append(Event(number, paper, 8, 2, (paper,), final.ready_on, asked, answered, reviewed, replaced))
    return Deal(number, events, closed)


def deals(seed=SEED, count=DEALS):
    rng = random.Random(seed)
    return [_deal(rng, n) for n in range(1, count + 1)]
